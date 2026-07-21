"""EFM validation math (W4_EFM_VALIDATION.md §2, V2_GOLDEN_TESTS.md GT-W4).
Three independent, real computations:
- human_efm_correlation / fleiss_kappa: need real `study_responses` — return
  None (not a fabricated number) until enough real responses exist.
- sensitivity_sweep / ablation_auc: need no human data at all, computed
  directly from the stimuli's own stored (and, for k, freshly re-derived)
  scores.
"""
from __future__ import annotations

from collections import Counter

import numpy as np
from scipy.stats import kendalltau, spearmanr
from sklearn.metrics import roc_auc_score
from sqlalchemy.orm import Session

from app.models import Alert, Flow, StudyResponse, StudyStimulus
from app.services import efm as efm_service
from app.services import explain

DEFAULT_ALPHAS = [0.3, 0.4, 0.5, 0.6, 0.7]
DEFAULT_LAMS = [0.3, 0.4, 0.5, 0.6, 0.7]
DEFAULT_KS = [5, 8, 10, 12, 15]
MIN_STIMULI_FOR_CORRELATION = 3
MIN_RATERS_FOR_KAPPA = 2


def human_efm_correlation(stimuli: list[StudyStimulus], responses: list[StudyResponse]) -> dict | None:
    """Spearman rho between mean human faithfulness rating (per stimulus) and
    the stimulus's real EFM. None if there isn't yet enough real response
    data — never a fabricated correlation."""
    efm_by_id = {s.id: s.efm for s in stimuli}
    ratings_by_stimulus: dict[str, list[int]] = {}
    for r in responses:
        if r.stimulus_id in efm_by_id:
            ratings_by_stimulus.setdefault(r.stimulus_id, []).append(r.faithfulness_rating)

    if len(ratings_by_stimulus) < MIN_STIMULI_FOR_CORRELATION:
        return None

    mean_ratings = [sum(v) / len(v) for v in ratings_by_stimulus.values()]
    efms = [efm_by_id[sid] for sid in ratings_by_stimulus]

    rho, p_value = spearmanr(mean_ratings, efms)
    if rho != rho:  # NaN (e.g. every EFM identical)
        return None
    return {"spearman_rho": float(rho), "p_value": float(p_value)}


def correlation_points(stimuli: list[StudyStimulus], responses: list[StudyResponse]) -> list[dict]:
    """Per-stimulus (mean human rating, real EFM, ground-truth planted flag)
    for stimuli that have at least one real response — the raw points behind
    `human_efm_correlation`'s rho, for the frontend scatter plot. Empty list
    (not fabricated points) if no responses exist yet."""
    stimuli_by_id = {s.id: s for s in stimuli}
    ratings_by_stimulus: dict[str, list[int]] = {}
    for r in responses:
        if r.stimulus_id in stimuli_by_id:
            ratings_by_stimulus.setdefault(r.stimulus_id, []).append(r.faithfulness_rating)

    return [
        {
            "stimulus_id": stimulus_id,
            "efm": stimuli_by_id[stimulus_id].efm,
            "mean_faithfulness_rating": sum(ratings) / len(ratings),
            "n_responses": len(ratings),
            "planted_low_faithfulness": stimuli_by_id[stimulus_id].planted_low_faithfulness,
        }
        for stimulus_id, ratings in ratings_by_stimulus.items()
    ]


def fleiss_kappa(responses: list[StudyResponse]) -> float | None:
    """Standard Fleiss' kappa over `faithfulness_rating` (1..5 Likert
    categories). None until at least MIN_RATERS_FOR_KAPPA participants have
    rated the same stimuli."""
    by_stimulus: dict[str, list[int]] = {}
    for r in responses:
        by_stimulus.setdefault(r.stimulus_id, []).append(r.faithfulness_rating)
    usable = {sid: ratings for sid, ratings in by_stimulus.items() if len(ratings) >= MIN_RATERS_FOR_KAPPA}
    if not usable:
        return None

    # Fleiss' kappa assumes a constant number of raters per item; use the
    # modal rater count and drop items that don't match it (documented
    # simplification for a real-world study where not everyone rates everything).
    modal_n = Counter(len(v) for v in usable.values()).most_common(1)[0][0]
    rows = [ratings for ratings in usable.values() if len(ratings) == modal_n]
    if len(rows) < 2:
        return None

    categories = sorted({rating for ratings in rows for rating in ratings})
    n_items = len(rows)
    category_counts = np.zeros((n_items, len(categories)))
    for i, ratings in enumerate(rows):
        for rating in ratings:
            category_counts[i, categories.index(rating)] += 1

    p_i = np.sum(category_counts * (category_counts - 1), axis=1) / (modal_n * (modal_n - 1))
    p_bar = float(np.mean(p_i))
    p_j = np.sum(category_counts, axis=0) / (n_items * modal_n)
    p_e = float(np.sum(p_j**2))

    if p_e >= 1.0:
        return 1.0 if p_bar >= 1.0 else 0.0
    return (p_bar - p_e) / (1 - p_e)


def _kendall_tau_vs_baseline(baseline_ranking: list[int], efms: list[float]) -> float:
    ranking = sorted(range(len(efms)), key=lambda i: efms[i])
    tau, _ = kendalltau(baseline_ranking, ranking)
    return float(tau) if tau == tau else 1.0  # every value tied -> perfectly "stable"


def sensitivity_sweep(
    db: Session,
    stimuli: list[StudyStimulus],
    alphas: list[float] = DEFAULT_ALPHAS,
    lams: list[float] = DEFAULT_LAMS,
    ks: list[int] = DEFAULT_KS,
) -> dict:
    """Real recomputation on all three axes:
    - alpha, lam: recomputed directly from each stimulus's stored
      ana/pc/hallucination_rate (efm.py's own formula), no LLM/model call.
    - k: genuinely re-runs SHAP at each k and re-scores ANA/PC against the
      stimulus's ORIGINAL claimed_features — a real (if pure-ML, cheap)
      recomputation, not an approximation.
    Reports Kendall's tau between each setting's resulting EFM ranking and
    the ranking at the stored (default) parameters — 1.0 = perfectly stable.
    """
    baseline_ranking = sorted(range(len(stimuli)), key=lambda i: stimuli[i].efm)

    alpha_taus = []
    for alpha in alphas:
        efms = [alpha * max(0.0, s.ana - 0.5 * s.hallucination_rate) + (1 - alpha) * s.pc for s in stimuli]
        alpha_taus.append(_kendall_tau_vs_baseline(baseline_ranking, efms))

    lam_taus = []
    for lam in lams:
        efms = [0.5 * max(0.0, s.ana - lam * s.hallucination_rate) + 0.5 * s.pc for s in stimuli]
        lam_taus.append(_kendall_tau_vs_baseline(baseline_ranking, efms))

    k_taus: list[float] = []
    for k in ks:
        efms = []
        for s in stimuli:
            alert = db.get(Alert, s.alert_id)
            flow = db.get(Flow, alert.flow_id) if alert is not None else None
            if alert is None or flow is None:
                efms.append(s.efm)
                continue
            attribution_k = explain.attribute_shap(flow.features_json, alert.predicted_class, alert.model_version_id, k=k)
            provided_features = [f["feature"] for f in attribution_k["top_features"]]

            def perturb_fn(feats: list[str]) -> dict:
                return explain.perturb(flow.features_json, feats, mode="remove")

            result = efm_service.compute(
                {"claimed_features": s.claimed_features_json}, attribution_k, provided_features, perturb_fn, k=k
            )
            efms.append(result["efm"])
        k_taus.append(_kendall_tau_vs_baseline(baseline_ranking, efms))

    # Paired with the swept values (not just the bare tau list) so callers
    # can label a heatmap axis without duplicating these constants.
    return {
        "alpha": {"values": alphas, "tau": alpha_taus},
        "lam": {"values": lams, "tau": lam_taus},
        "k": {"values": ks, "tau": k_taus},
    }


def ablation_auc(stimuli: list[StudyStimulus]) -> dict:
    """E10c: does ANA alone, PC alone, or full EFM best separate real
    (planted_low_faithfulness=False) from planted (True) stimuli? Real AUC
    over the stimuli's own stored scores and ground-truth labels."""
    labels = [1 if s.planted_low_faithfulness else 0 for s in stimuli]
    if len(set(labels)) < 2:
        return {"ana_only": None, "pc_only": None, "efm": None}

    # Low score should predict "planted" (label 1) -> score by -value.
    return {
        "ana_only": float(roc_auc_score(labels, [-s.ana for s in stimuli])),
        "pc_only": float(roc_auc_score(labels, [-s.pc for s in stimuli])),
        "efm": float(roc_auc_score(labels, [-s.efm for s in stimuli])),
    }
