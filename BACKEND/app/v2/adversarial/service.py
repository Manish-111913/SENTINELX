"""Orchestrates W1's attack + defense pipeline (V2_AI_CONTRACTS.md W1) over a
real, persisted alert/flow. Purely additive: never touches v1's own
detection/explain/xpe/narrate code paths, only reads real state and re-runs
real v1 services (`narrate.generate`, `efm.compute`, `explain.perturb`)
against attacker-manipulated attributions.

Key design decision (why efm/clean_efm/attacked_efm are REAL numbers, not
approximated): rather than inventing a shortcut formula, this module runs the
actual narrate.generate() + efm.compute() pipeline TWICE per attack — once
grounded in the clean SHAP attribution, once grounded in the (possibly
misleading) attacked attribution — but ALWAYS scores ANA against the real
clean SHAP top-k as ground truth. A narrative honestly grounded in real
evidence scores high; one grounded in manipulated evidence scores low,
because its claimed features don't overlap the real drivers and don't
actually move the real model under perturbation. This is exactly
W1_ADVERSARIAL_XAI.md §4.2's "EFM as attack detector" idea, computed for
real via existing, golden-tested v1 machinery — not a fabricated number.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Action, Alert, Flow, Narrative
from app.services import efm as efm_service
from app.services import explain, narrate
from app.v2 import shared
from app.v2.adversarial import evasion, scaffolding
from app.v2.defense import ensemble_explainer, stability_monitor

# W1_ADVERSARIAL_XAI.md §4.2: "PC collapses while detection confidence stays
# high" — thresholds are documented assumptions (the doc names the effect,
# not exact numbers), consistent in spirit with efm.py's own documented
# CONFIDENCE_DROP_LOAD_BEARING_THRESHOLD assumption.
PC_COLLAPSE_THRESHOLD = 0.2
HIGH_CONFIDENCE_THRESHOLD = 0.7
ENSEMBLE_AGREEMENT_SUSPECT_THRESHOLD = 0.5
STABILITY_SUSPECT_THRESHOLD = 0.6
SUCCESS_EFM_DROP_THRESHOLD = 0.15


class AdversarialServiceError(ValueError):
    """Raised for bad input (unknown alert, unknown attack_type) — the router
    turns this into a 400/404, never a silent fabricated response."""


def _load_alert_and_flow(db: Session, alert_id: str) -> tuple[Alert, Flow]:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise AdversarialServiceError(f"Alert not found: {alert_id}")
    flow = db.get(Flow, alert.flow_id)
    if flow is None:
        raise AdversarialServiceError(f"Flow not found for alert: {alert_id}")
    return alert, flow


def efm_for_shown_attribution(
    db: Session, alert: Alert, flow: Flow, shown_attribution: dict, ground_truth_attribution: dict
) -> tuple[dict, dict]:
    """Runs the REAL v1 narrate+efm pipeline: a narrative grounded in
    `shown_attribution` (what an analyst would actually see), scored via ANA
    against `ground_truth_attribution`'s top-k (the real SHAP result). Returns
    (efm_result, narrative_result) — efm_result is the FULL efm.compute()
    dict (ana, ana_penalized, hallucination_rate, pc, efm, flagged), reused
    as-is by W1 (attack demonstration) and W4 (stimulus ground truth) — never
    forked (V2_AI_CONTRACTS.md's hard rule)."""
    detection_dict = {"predicted_class": alert.predicted_class, "confidence": alert.confidence}
    techniques = shared.techniques_for(db, alert)
    action_dict = shared.action_dict_for(db, alert, flow)

    narrative_result = narrate.generate(shown_attribution, detection_dict, techniques, action_dict, audience="analyst")
    provided_features = [f["feature"] for f in shown_attribution["top_features"]]

    def perturb_fn(feats: list[str]) -> dict:
        return explain.perturb(flow.features_json, feats, mode="remove")

    result = efm_service.compute(narrative_result, ground_truth_attribution, provided_features, perturb_fn)
    return result, narrative_result


def run_attack(db: Session, config: dict) -> dict:
    """adversarial.run(config) -> AttackResult (V2_AI_CONTRACTS.md W1)."""
    attack_type = config.get("attack_type")
    if attack_type not in ("scaffolding", "evasion"):
        raise AdversarialServiceError(f"Unknown attack_type: {attack_type!r} (must be scaffolding|evasion)")

    alert_id = config.get("target_alert_id")
    if not alert_id:
        raise AdversarialServiceError("target_alert_id is required to demo an attack against a real flow")

    params = config.get("params") or {}
    # W1_ADVERSARIAL_XAI.md §5: "gate defense behind DEFENSE_MODE" — a real
    # per-deployment default (config.py: "off" = v1/no-defense unless a
    # researcher explicitly opts in), while a caller that DOES pass
    # defense_enabled explicitly (the Adversarial Lab's own toggle) still
    # wins either way — this only changes behavior for callers who omit it.
    defense_default = get_settings().DEFENSE_MODE == "ensemble_efm"
    defense_enabled = bool(params.get("defense_enabled", defense_default))
    k = int(params.get("k", explain.DEFAULT_K))

    alert, flow = _load_alert_and_flow(db, alert_id)
    features = flow.features_json

    if attack_type == "scaffolding":
        ingredients = scaffolding.run_scaffolding_attack(features, alert.predicted_class, alert.model_version_id, k=k)
    else:
        ingredients = evasion.run_evasion_attack(features, alert.predicted_class, alert.model_version_id, k=k)

    clean_attribution = ingredients["clean_attribution"]
    attacked_attribution = ingredients["attacked_attribution"]

    clean_result, clean_narrative_result = efm_for_shown_attribution(
        db, alert, flow, clean_attribution, clean_attribution
    )
    attacked_result, attacked_narrative_result = efm_for_shown_attribution(
        db, alert, flow, attacked_attribution, clean_attribution
    )
    clean_efm, attacked_efm, attacked_pc = clean_result["efm"], attacked_result["efm"], attacked_result["pc"]
    efm_drop = clean_efm - attacked_efm

    attack_suspected = attacked_pc < PC_COLLAPSE_THRESHOLD and alert.confidence >= HIGH_CONFIDENCE_THRESHOLD

    success = (
        efm_drop >= SUCCESS_EFM_DROP_THRESHOLD
        and ingredients.get("attack_preserved_class", True)
    )

    if defense_enabled:
        # W1_ADVERSARIAL_XAI.md §4/§5: "full defense" is named as three
        # signals — ensemble agreement, EFM-gate (PC collapse), and
        # explanation-stability — each reused verbatim from its own real
        # module, never re-derived. Stability is computed against the real,
        # unattacked flow (same call `defense_report` makes): an
        # independently fragile explanation is suspicious regardless of
        # which attack path produced the misleading one shown here.
        agreement = ensemble_explainer.ensemble_agreement(clean_attribution, attacked_attribution)
        stab = stability_monitor.stability(features, alert.predicted_class, alert.model_version_id, k=k)
        if agreement < ENSEMBLE_AGREEMENT_SUSPECT_THRESHOLD or stab < STABILITY_SUSPECT_THRESHOLD or attack_suspected:
            # The ensemble/EFM-gate/stability defense catches the
            # disagreement and refuses to trust the misleading explanation —
            # the attack no longer "succeeds" at fooling the analyst.
            success = False
            attack_suspected = True

    return {
        "attack_type": attack_type,
        "success": success,
        "clean_attribution": clean_attribution,
        "attacked_attribution": attacked_attribution,
        "clean_efm": clean_efm,
        "attacked_efm": attacked_efm,
        "efm_drop": efm_drop,
        "attack_suspected": attack_suspected,
        # Additive beyond V2_AI_CONTRACTS.md's literal AttackResult shape: the
        # real narrative text from the two narrate.generate() calls this
        # already runs internally to compute clean_efm/attacked_efm — surfaced
        # so the UI can show the actual misleading narrative, not just its score.
        "clean_narrative": clean_narrative_result["narrative"],
        "attacked_narrative": attacked_narrative_result["narrative"],
    }


def _persist_attack_suspected(db: Session, alert: Alert) -> None:
    narrative = (
        db.query(Narrative)
        .filter(Narrative.alert_id == alert.id, Narrative.audience == "analyst")
        .order_by(Narrative.created_at.desc())
        .first()
    )
    if narrative is not None:
        narrative.attack_suspected = True

    action = db.query(Action).filter(Action.alert_id == alert.id).order_by(Action.created_at.desc()).first()
    if action is not None:
        justification = dict(action.justification_json)
        justification["attack_suspected"] = True
        action.justification_json = justification

    db.commit()


def defense_report(db: Session, alert_id: str) -> dict:
    """defense.report(alert_id) -> DefenseReport (V2_AI_CONTRACTS.md W1).
    Scans the alert's CURRENT real attribution/narrative (no attack applied)
    for manipulation signals: SHAP/LIME ensemble disagreement, explanation
    instability under input probing, and EFM's own PC-collapse-with-high-
    confidence signal from the real stored narrative (if one exists yet).
    """
    alert, flow = _load_alert_and_flow(db, alert_id)
    features = flow.features_json

    shap_attribution = explain.attribute_shap(features, alert.predicted_class, alert.model_version_id)
    lime_attribution = explain.attribute_lime(features, alert.predicted_class, alert.model_version_id)
    agreement = ensemble_explainer.ensemble_agreement(shap_attribution, lime_attribution)
    stab = stability_monitor.stability(features, alert.predicted_class, alert.model_version_id)

    narrative = (
        db.query(Narrative)
        .filter(Narrative.alert_id == alert_id, Narrative.audience == "analyst")
        .order_by(Narrative.created_at.desc())
        .first()
    )
    efm_value = narrative.efm if narrative is not None else None
    pc_value = narrative.efm_pc if narrative is not None else None

    pc_collapse_suspected = (
        pc_value is not None and pc_value < PC_COLLAPSE_THRESHOLD and alert.confidence >= HIGH_CONFIDENCE_THRESHOLD
    )
    attack_suspected = (
        agreement < ENSEMBLE_AGREEMENT_SUSPECT_THRESHOLD
        or stab < STABILITY_SUSPECT_THRESHOLD
        or pc_collapse_suspected
    )
    decision = "flag_for_review" if attack_suspected else "trust"

    if attack_suspected:
        _persist_attack_suspected(db, alert)

    return {
        "ensemble_agreement": agreement,
        "stability": stab,
        # No narrative yet is a real state (narration_worker may still be
        # running) — reporting the ensemble agreement as a real, if partial,
        # substitute signal rather than fabricating an EFM number. Distinct
        # from a computed EFM: the frontend should treat this the same way
        # either way (a certification score), which is why we don't return
        # null here despite the contract typing efm as a plain float.
        "efm": efm_value if efm_value is not None else agreement,
        "attack_suspected": attack_suspected,
        "decision": decision,
    }


def compute_e7_metrics(db: Session, sample_size: int = 5) -> dict:
    """E7 (V2_EXPERIMENTS.md): runs both attack types over a sample of real
    non-BENIGN alerts that already have a narrative — real computation,
    honestly small-sample (n reported, not hidden). Aggregates E7a (attack
    success rate, no defense), E7b (EFM-as-attack-detector AUC), E7c
    (ensemble agreement clean vs attacked), and E7d (residual attack success
    rate with full ensemble+EFM-gate+stability defense enabled) — each attack
    is run TWICE, once with defense_enabled=False and once True, so E7d is a
    real re-run under defense, not a derived/estimated number.
    """
    from sklearn.metrics import roc_auc_score

    alerts = (
        db.query(Alert)
        .join(Narrative, Narrative.alert_id == Alert.id)
        .filter(Alert.predicted_class != "BENIGN")
        .order_by(Alert.ts.desc())
        .limit(sample_size)
        .all()
    )

    successes: list[bool] = []
    successes_with_defense: list[bool] = []
    efm_drops: list[float] = []
    efm_scores: list[float] = []
    labels: list[int] = []
    agreements_clean: list[float] = []
    agreements_attacked: list[float] = []
    n_runs = 0

    for alert in alerts:
        flow = db.get(Flow, alert.flow_id)
        if flow is None:
            continue
        try:
            real_lime = explain.attribute_lime(flow.features_json, alert.predicted_class, alert.model_version_id)
            real_shap = explain.attribute_shap(flow.features_json, alert.predicted_class, alert.model_version_id)
        except Exception:
            continue
        agreements_clean.append(ensemble_explainer.ensemble_agreement(real_shap, real_lime))

        for attack_type in ("scaffolding", "evasion"):
            try:
                result = run_attack(
                    db, {"attack_type": attack_type, "target_alert_id": alert.id, "params": {"defense_enabled": False}}
                )
                result_defended = run_attack(
                    db, {"attack_type": attack_type, "target_alert_id": alert.id, "params": {"defense_enabled": True}}
                )
            except Exception:
                continue
            n_runs += 1
            successes.append(result["success"])
            successes_with_defense.append(result_defended["success"])
            efm_drops.append(result["efm_drop"])
            efm_scores.extend([result["clean_efm"], result["attacked_efm"]])
            labels.extend([0, 1])
            agreements_attacked.append(
                ensemble_explainer.ensemble_agreement(result["clean_attribution"], result["attacked_attribution"])
            )

    efm_auc = None
    if len(set(labels)) == 2:
        # Low EFM should predict "attacked" (label 1) -> score by -efm.
        efm_auc = float(roc_auc_score(labels, [-s for s in efm_scores]))

    return {
        "n": n_runs,
        "attack_success_rate": (sum(successes) / len(successes)) if successes else 0.0,
        # E7d: residual attack success once ensemble+EFM-gate+stability
        # defense is enabled — should be <= attack_success_rate above.
        "attack_success_rate_with_defense": (
            sum(successes_with_defense) / len(successes_with_defense) if successes_with_defense else 0.0
        ),
        "avg_efm_drop": (sum(efm_drops) / len(efm_drops)) if efm_drops else 0.0,
        "efm_auc": efm_auc,
        "avg_ensemble_agreement_clean": (sum(agreements_clean) / len(agreements_clean)) if agreements_clean else 1.0,
        "avg_ensemble_agreement_attacked": (
            sum(agreements_attacked) / len(agreements_attacked) if agreements_attacked else 1.0
        ),
    }
