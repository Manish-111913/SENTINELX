"""R3 -- deterministic response-gating scenarios (no real LLM).

Answers Reviewer 3, point 3: the 53/53 result shows ordering on the evaluated
actions but "does not demonstrate the hold behavior", and the paper must say
"whether a flagged EFM result changes the response, triggers review, or is only
recorded".

Each scenario pushes ONE real held-out CICIDS2017 flow (taken from the
publication run) through the real, unmodified ingestion pipeline
(app.services.ingestion.process_flow: detect -> SHAP -> alert -> correlate ->
risk -> XPE -> narration -> EFM -> reconcile) with the real backed-up
CICIDS2017 model. Only two things are replaced, because they are not what is
being tested:
  * the LLM, by a deterministic stub that returns a faithful, an unfaithful,
    a hallucinating, or an unparseable narrative;
  * RAG retrieval, by a direct lookup of the mapped ATT&CK technique row.
Policies and safe mode are set per scenario. The script records the action's
status when XPE created it (from the audit log), its final status after EFM
reconciliation, approval rows, and simulated firewall rules.

Writes only outputs/gating_scenarios.{csv,json} and a throwaway SQLite DB in
outputs/.
"""
import json
import os
import sys

from _common import BACKEND, OUT, REAL_ARTIFACTS, ro_connect

DB_PATH = OUT / "gating_scenarios.db"
if DB_PATH.exists():
    DB_PATH.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{DB_PATH.as_posix()}"
os.environ.setdefault("TF_USE_LEGACY_KERAS", "0")
sys.path.insert(0, str(BACKEND))

import pandas as pd  # noqa: E402

from app import models  # noqa: E402,F401  (registers all tables)
from app import seed  # noqa: E402
from app.db import Base, SessionLocal, engine  # noqa: E402
from app.models import (  # noqa: E402
    Action, Alert, Approval, AuditLog, FirewallRule, ModelVersion, Narrative, Policy, ThreatTechnique,
)
from app.services import detection, ingestion, preprocess, rag, xpe  # noqa: E402

# Point inference at the real CICIDS2017 artifacts (read-only), not at
# BACKEND/app/ml/artifacts/ (which currently holds the synthetic test fixture).
preprocess.FEATURE_NAMES_PATH = REAL_ARTIFACTS / "feature_names.json"
detection.ARTIFACTS_DIR = REAL_ARTIFACTS


def _stub_retrieve(technique_id, predicted_class, k_neighbors=2, db=None):
    t = db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == technique_id).first()
    return [{"technique_id": t.technique_id, "name": t.name, "tactic": t.tactic, "severity": t.severity,
             "description": t.description, "mitigation": t.mitigation}] if t else []


rag.retrieve = _stub_retrieve


def _features_in_prompt(user_prompt: str) -> list[str]:
    block = user_prompt.split("TOP CONTRIBUTING FEATURES")[1].split("\n\n")[0]
    return [ln[2:].split(" | ")[0] for ln in block.splitlines() if ln.startswith("- ")]


class StubLLM:
    provider_name = "stub"
    model_name = "deterministic-stub"

    def __init__(self, kind: str, on_call=None):
        self.kind = kind
        self.on_call = on_call  # optional hook run while narration is in progress

    def complete(self, system, user, schema=None) -> str:
        if self.on_call is not None:
            self.on_call()
        feats = _features_in_prompt(user)
        if self.kind == "unparseable":
            return "Sorry, I cannot produce JSON for this request."
        if self.kind == "faithful":
            claimed = feats  # cites all ten attributed features
        elif self.kind == "unfaithful":
            claimed = feats[-1:]  # cites only the lowest-ranked attributed feature
        elif self.kind == "hallucinating":
            claimed = ["Payload Entropy", feats[-1]]  # one name that was never provided
        else:
            raise ValueError(self.kind)
        return json.dumps({"narrative": f"Stub narrative citing {', '.join(claimed)}.",
                           "claimed_features": claimed, "claimed_techniques": []})


# --- setup -------------------------------------------------------------------
Base.metadata.create_all(bind=engine)
db = SessionLocal()
seed.seed_threat_techniques(db)
for kind, fname in (("xgboost", "xgboost.pkl"), ("mlp", "mlp.keras"), ("scaler", "scaler.pkl"),
                    ("shap", "shap_explainer.pkl")):
    db.add(ModelVersion(name=f"{kind}_v1", kind=kind, path=str(REAL_ARTIFACTS / fname), dataset="cicids"))
db.commit()

# Real held-out flows from the publication run, by predicted class.
con = ro_connect()
pool: dict[str, list[dict]] = {}
for cls, fjson in con.execute(
    "select a.predicted_class, f.features_json from alerts a join flows f on f.id=a.flow_id order by a.ts"
):
    pool.setdefault(cls, []).append(json.loads(fjson))

SCENARIOS = [
    # id, class, policy (autonomy, action_type) or None, narrative kind, safe_mode,
    # tamper: None, or (how the justification is damaged after creation, what is then attempted)
    ("G1", "DoS-Hulk", ("autonomous", "rate_limit"), "faithful", False, None),
    ("G2", "DoS-Hulk", ("autonomous", "rate_limit"), "unfaithful", False, None),
    ("G3", "DoS-Hulk", ("autonomous", "rate_limit"), "hallucinating", False, None),
    ("G4", "DoS-Hulk", ("autonomous", "rate_limit"), "unparseable", False, None),
    ("G5", "DoS-Hulk", ("approval_required", "block_ip"), "faithful", False, None),
    ("G6", "SSH-Patator", ("suggest", "lock_account"), "faithful", False, None),
    ("G7", "SSH-Patator", ("suggest", "lock_account"), "unfaithful", False, None),
    ("G8", "FTP-Patator", None, "unfaithful", False, None),
    ("G9", "PortScan", ("autonomous", "block_ip"), "faithful", False, None),
    ("G10", "DoS-Hulk", ("autonomous", "terminate_session"), "faithful", False, None),
    # Missing / incomplete justification, then an attempt to make the action take effect.
    ("G12", "SSH-Patator", ("approval_required", "lock_account"), "faithful", False, ("empty", "approve")),
    ("G13", "SSH-Patator", ("approval_required", "lock_account"), "faithful", False, ("no_evidence", "approve")),
    ("G14", "DoS-Hulk", ("autonomous", "rate_limit"), "faithful", False, ("no_evidence", "during_narration")),
    # Safe mode last: enabling it retroactively converts every pending action to a suggestion.
    ("G11", "DoS-Hulk", ("autonomous", "rate_limit"), "faithful", True, None),
]

results = []
used = {}
for i, (sid, cls, pol, kind, safe, tamper) in enumerate(SCENARIOS, start=1):
    db.query(Policy).delete()
    if pol is not None:
        db.add(Policy(name=f"{sid}-policy", match_class=cls, min_risk=0.0, action_type=pol[1],
                      autonomy=pol[0], reversible=True, enabled=True))
    db.commit()
    xpe.set_safe_mode(db, safe)

    j = used.get(cls, 0)
    used[cls] = j + 1
    row = dict(pool[cls][j])
    row["Source IP"] = f"192.0.2.{i}"  # documentation range; keeps scenarios from de-duplicating

    hook = None
    if tamper is not None and tamper[1] == "during_narration":
        def hook():
            # The action was created by XPE before narration; damage its justification
            # now, i.e. after creation and before the post-EFM autonomous release.
            act = db.query(Action).order_by(Action.created_at.desc()).first()
            act.justification_json = {k: v for k, v in act.justification_json.items() if k != "evidence"}
    alert = ingestion.process_flow(db, row, model="xgboost", llm_client=StubLLM(kind, on_call=hook))
    assert alert is not None and alert.predicted_class == cls, (sid, alert)
    action = db.query(Action).filter(Action.alert_id == alert.id).order_by(Action.created_at.desc()).first()
    created = (db.query(AuditLog)
               .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_created").first())
    narrative = db.query(Narrative).filter(Narrative.alert_id == alert.id).first()
    approvals = db.query(Approval).filter(Approval.action_id == action.id).all()
    rules = db.query(FirewallRule).filter(FirewallRule.created_by_action == action.id).count()
    jus = action.justification_json
    results.append({
        "scenario": sid,
        "class": cls,
        "confidence": round(alert.confidence, 6),
        "risk_score": round(action.risk_score, 4),
        "risk_band": jus["risk_band"],
        "policy": "none" if pol is None else f"{pol[0]}:{pol[1]}",
        "reversible": jus["rollback"]["reversible"],
        "safe_mode": safe,
        "narrative": kind,
        "efm_A": round(narrative.efm_ana, 3),
        "efm_P": round(narrative.efm_pc, 3),
        "efm": round(narrative.efm, 3),
        "flagged": narrative.flagged,
        "action_type": action.action_type,
        "status_at_xpe": created.detail_json["status"],
        "final_status": action.status,
        "human_required": jus["human"]["required"],
        "approval_rows": len(approvals),
        "simulated_firewall_rules": rules,
        "justification_complete": xpe.is_valid_justification(jus),
        "justification_has_efm": jus["faithfulness"]["efm"] is not None,
        "tampering": "none",
        "attempt": "none",
        "attempt_refused": None,
        "blocked_audit_events": 0,
    })
    if tamper is not None and tamper[1] == "during_narration":
        results[-1].update({
            "justification_complete": xpe.is_valid_justification(action.justification_json),
            "tampering": "evidence field removed during narration",
            "attempt": "autonomous release after passing EFM",
            "attempt_refused": action.status != "applied",
            "blocked_audit_events": db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_blocked").count(),
        })
    elif tamper is not None:
        how, attempt = tamper
        damaged = {} if how == "empty" else {k: v for k, v in jus.items() if k != "evidence"}
        action.justification_json = damaged
        db.commit()
        db.refresh(action)
        refused = False
        if attempt == "approve":  # an analyst tries to approve the held action
            try:
                xpe.approve(db, action, decided_by="analyst-sim")
            except xpe.InvalidJustificationError:
                refused = True
        else:  # a later, passing EFM tries to release the autonomous action
            xpe.reconcile_after_narration(db, action, flagged=False)
            db.commit()
            refused = True
        db.refresh(action)
        results[-1].update({
            "final_status": action.status,
            "simulated_firewall_rules": db.query(FirewallRule)
            .filter(FirewallRule.created_by_action == action.id).count(),
            "justification_complete": xpe.is_valid_justification(action.justification_json),
            "tampering": "justification emptied" if how == "empty" else "evidence field removed",
            "attempt": "analyst approval" if attempt == "approve" else "release after passing EFM",
            "attempt_refused": refused and action.status != "applied",
            "blocked_audit_events": db.query(AuditLog)
            .filter(AuditLog.entity_id == action.id, AuditLog.event_type == "action_blocked").count(),
        })
    print(results[-1])

# Structural check of the validity predicate itself.
sample = next(dict(a.justification_json) for a in db.query(Action).all()
              if xpe.is_valid_justification(a.justification_json))
broken_evidence = {k: v for k, v in sample.items() if k != "evidence"}
broken_trigger = {**sample, "trigger": {k: v for k, v in sample["trigger"].items() if k != "confidence"}}
validity_checks = {
    "complete_object": xpe.is_valid_justification(sample),
    "evidence_removed": xpe.is_valid_justification(broken_evidence),
    "trigger_confidence_removed": xpe.is_valid_justification(broken_trigger),
}
db.close()

df = pd.DataFrame(results)
df = df.iloc[df["scenario"].str[1:].astype(int).argsort()].reset_index(drop=True)
df.to_csv(OUT / "gating_scenarios.csv", index=False)
(OUT / "gating_scenarios.json").write_text(
    json.dumps({"scenarios": results, "validity_predicate_checks": validity_checks,
                "notes": "Real model, real SHAP, real XPE/EFM/reconciliation code; stub LLM and stub RAG lookup. "
                         "Policies use min_risk=0.0 so the scenario's policy always matches."},
               indent=2, default=str), encoding="utf-8")
pd.set_option("display.width", 250)
print(df.drop(columns=["confidence"]).to_string(index=False))
print(validity_checks)
