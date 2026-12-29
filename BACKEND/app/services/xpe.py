"""Explainable Prevention Engine (C1) — no destructive action executes without
a Justification Object bound to the evidence that caused it (IPS.md §1-§2,
EXPLAINABLE_AI.md §3, SRS BR-1).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    Action,
    Alert,
    Approval,
    Attribution,
    Flow,
    Incident,
    Policy,
    Rollback,
    SystemSetting,
    ThreatTechnique,
)
from app.services import audit, correlation, events, risk
from app.services.enforcer import get_enforcer
from app.services.threat_map import CLASS_TECHNIQUE_MAP


def _action_event_payload(action: Action) -> dict:
    return {
        "id": action.id,
        "alert_id": action.alert_id,
        "action_type": action.action_type,
        "target": action.target,
        "status": action.status,
        "risk_score": action.risk_score,
    }

ACTION_TYPES = {
    "BLOCK_IP",
    "RATE_LIMIT",
    "ISOLATE_HOST",
    "LOCK_ACCOUNT",
    "TERMINATE_SESSION",
    "QUARANTINE",
    "SUGGEST_ONLY",
}
RESTORE_ACTION = {
    "BLOCK_IP": "UNBLOCK_IP",
    "RATE_LIMIT": "REMOVE_RATE_LIMIT",
    "ISOLATE_HOST": "REJOIN_HOST",
    "LOCK_ACCOUNT": "UNLOCK_ACCOUNT",
    "QUARANTINE": "RELEASE",
    "TERMINATE_SESSION": None,
    "SUGGEST_ONLY": None,
}
# TERMINATE_SESSION is explicitly called out as irreversible in the P4 spec;
# every other action type stores its inverse and is reversible by default (the
# owning Policy row can still mark a given action_type non-reversible).
IRREVERSIBLE_ACTION_TYPES = {"TERMINATE_SESSION"}

# BR-2 requires human approval whenever risk sits in the "ambiguous band" but
# doesn't pin an exact boundary anywhere in the docs. Medium (GT-4's own
# 0.3-0.7 band) is the only band that isn't already confidently low or
# confidently high — treated as "ambiguous" here. Documented assumption.
AMBIGUOUS_RISK_BANDS = {"Medium"}

_TERMINAL_STATUSES = ("pending", "suggested")


# --- safe mode (SRS FR-P6/BR-3) --------------------------------------------


def is_safe_mode(db: Session) -> bool:
    row = db.query(SystemSetting).filter(SystemSetting.key == "safe_mode").first()
    return bool(row.value_json) if row is not None else False


def set_safe_mode(db: Session, enabled: bool, actor_id: str | None = None) -> bool:
    row = db.query(SystemSetting).filter(SystemSetting.key == "safe_mode").first()
    if row is None:
        db.add(SystemSetting(key="safe_mode", value_json=enabled))
    else:
        row.value_json = enabled

    if enabled:
        _convert_pending_actions_to_suggestions(db)

    # SRS FR-A3: "config changes" are audited — logged in the same
    # transaction as the setting change itself (see audit.log_event).
    audit.log_event(
        db,
        actor_id=actor_id,
        event_type="safe_mode_changed",
        entity_type="system_setting",
        entity_id="safe_mode",
        detail={"enabled": enabled},
    )
    db.commit()
    return enabled


def _convert_pending_actions_to_suggestions(db: Session) -> None:
    """SRS AC-4 / IPS.md §8: turning safe mode ON converts every action still
    awaiting a human decision into a pure suggestion retroactively — not just
    ones created after the toggle. Applied/rejected/rolled_back actions are
    terminal and left alone (can't retroactively un-apply an effect)."""
    pending_actions = (
        db.query(Action)
        .filter(Action.status == "pending", Action.action_type != "SUGGEST_ONLY")
        .all()
    )
    for action in pending_actions:
        action.status = "suggested"
        action.action_type = "SUGGEST_ONLY"
        # Tolerate a missing/incomplete justification: safe mode is the
        # emergency switch and must never fail; such an action still becomes
        # an effect-free suggestion (and stays unenforceable, see _apply).
        justification = dict(action.justification_json or {})
        justification["action_type"] = "SUGGEST_ONLY"
        justification["policy"] = {**(justification.get("policy") or {}), "autonomy": "suggest"}
        justification["rollback"] = {"reversible": True, "restore_action": None, "ttl_seconds": None}
        action.justification_json = justification
        events.emit("new_pending_action", _action_event_payload(action))


# --- policy matching (IPS.md §3.2) ------------------------------------------


def select_policy(alert: Alert, risk_score: float, db: Session) -> Policy | None:
    """IPS.md §2 "match policies(class, risk_band)": the strictest satisfied
    policy — the highest min_risk threshold the alert's risk_score still
    clears."""
    return (
        db.query(Policy)
        .filter(
            Policy.match_class == alert.predicted_class,
            Policy.enabled.is_(True),
            Policy.min_risk <= risk_score,
        )
        .order_by(Policy.min_risk.desc())
        .first()
    )


def _action_target(flow: Flow) -> str:
    # No asset/account identity model exists yet (detection is network-flow-only),
    # so every action type currently targets the flow's source IP — the best
    # available identifier. Documented simplification (IPS.md §4 lists targets
    # generically per action_type; it doesn't define one for LOCK_ACCOUNT etc.
    # in a flow-only system).
    return flow.src_ip


def _evidence(alert: Alert, flow: Flow, db: Session) -> dict:
    attribution = (
        db.query(Attribution)
        .filter(Attribution.alert_id == alert.id, Attribution.method == "shap")
        .first()
    )
    top_features = attribution.top_features_json if attribution is not None else []

    technique_id = CLASS_TECHNIQUE_MAP.get(alert.predicted_class)
    technique = (
        db.query(ThreatTechnique).filter(ThreatTechnique.technique_id == technique_id).first()
        if technique_id
        else None
    )
    attack_technique = f"{technique.technique_id} {technique.name}" if technique is not None else ""

    iocs = [f"src_ip:{flow.src_ip}", f"dst_port:{flow.dst_port}"]
    return {"top_features": top_features, "attack_technique": attack_technique, "iocs": iocs}


def _gate(risk_band: str, policy: Policy | None, efm: float | None) -> tuple[bool, str]:
    """Gating logic for the non-safe-mode path (IPS.md §2/§3.5, SRS BR-2,
    AI_GOLDEN_TESTS.md GT-4/GT-5): ambiguous risk -> approval; else policy
    autonomy. Safe mode is handled entirely by the caller (IPS.md §8: it forces
    the action_type itself to SUGGEST_ONLY, not just this gate).
    An "autonomous" policy is still held to approval while its narrative/EFM
    hasn't been computed (always true until the Phase-7 narration worker
    exists) — BR-2 treats an unverified narrative the same as a failing one.
    Returns (human_required, status).
    """
    if risk_band in AMBIGUOUS_RISK_BANDS:
        return True, "pending"
    if policy is None:
        return True, "suggested"
    if policy.autonomy == "suggest":
        return True, "suggested"
    if policy.autonomy == "approval_required":
        return True, "pending"
    if policy.autonomy == "autonomous":
        if efm is None:
            return True, "pending"
        return False, "applied"
    return True, "pending"


def build_justification(
    action_id: str,
    alert: Alert,
    flow: Flow,
    risk_score: float,
    band: str,
    policy: Policy | None,
    action_type: str,
    reversible: bool,
    ttl_seconds: int | None,
    human_required: bool,
    db: Session,
    rl_decision: dict | None = None,
) -> dict:
    """AI_CONTRACTS.md §6 Justification Object — built BEFORE any effect (BR-1).

    `rl_decision` (v2 W5, W5_RL_PREVENTION.md §4): when POLICY_SOURCE=rl chose
    this action (see xpe.create_action), the real dict returned by
    app.v2.rl.policy_service.decide — {action_type, reward_attribution,
    uncertainty, deferred_to_human, checkpoint_version, risk_score}. None (the
    default) reproduces the exact v1/static justification this function has
    always built.
    """
    return {
        "action_id": action_id,
        "alert_id": alert.id,
        "action_type": action_type,
        "target": _action_target(flow),
        "risk_score": risk_score,
        "risk_band": band,
        "trigger": {
            "detection_model": "xgboost",
            "predicted_class": alert.predicted_class,
            "confidence": alert.confidence,
        },
        "evidence": _evidence(alert, flow, db),
        "policy": {
            "rule_id": policy.id if policy is not None else None,
            "autonomy": policy.autonomy if policy is not None else "suggest",
            # v2 W5 (V2_AI_CONTRACTS.md): "static" unless POLICY_SOURCE=rl
            # actually chose this action (create_action) or a researcher
            # later marks one via app/v2/rl/service.py's compare endpoint.
            "source": "rl" if rl_decision is not None else "static",
        },
        "narrative": None,
        "faithfulness": {"efm": None, "flagged": False},
        "rollback": {
            "reversible": reversible,
            "restore_action": RESTORE_ACTION.get(action_type),
            "ttl_seconds": ttl_seconds,
        },
        "human": {"required": human_required, "decided_by": None, "decided_at": None},
        # v2 W3 (V2_AI_CONTRACTS.md): always present, None until a researcher
        # computes it via GET /v2/recourse/{alert_id} (app/v2/explain/service.py),
        # which persists the real result back into this same key. Purely
        # additive — v1's own justification-building control flow is untouched.
        "recourse": None,
        # v2 W5 (V2_AI_CONTRACTS.md): real reward-component attribution +
        # uncertainty from policy_service.decide when RL chose this action;
        # None (v1/static behavior) otherwise.
        "rl_reason": rl_decision["reward_attribution"] if rl_decision is not None else None,
        "uncertainty": rl_decision["uncertainty"] if rl_decision is not None else None,
    }


def _resolve_action_type(policy: Policy | None, forced_action_type: str | None) -> str:
    raw = forced_action_type or (policy.action_type if policy is not None else None)
    if raw is None:
        return "SUGGEST_ONLY"
    upper = raw.upper()
    return upper if upper in ACTION_TYPES else "SUGGEST_ONLY"


class InvalidJustificationError(ValueError):
    """Raised when an action would reach the enforcer without a complete
    Justification Object (BR-1). A ValueError subclass so the actions router
    turns it into an HTTP 400 like every other refused state transition."""


def _require_complete_justification(db: Session, action: Action) -> None:
    """BR-1 at enforcement time: the Justification Object is built together
    with the action record, but nothing may reach the enforcer unless that
    object is still structurally complete when the effect is about to happen
    (guards against a missing, truncated, or tampered justification). Logs an
    audit event and raises; the action keeps its current (non-applied) status."""
    if is_valid_justification(action.justification_json):
        return
    audit.log_event(
        db,
        actor_id=None,
        event_type="action_blocked",
        entity_type="action",
        entity_id=action.id,
        detail={"reason": "incomplete_justification"},
    )
    raise InvalidJustificationError(
        f"Action {action.id} has no complete justification object; refusing to enforce it"
    )


def _apply(db: Session, action: Action) -> None:
    _require_complete_justification(db, action)
    get_enforcer().apply(db, action)
    action.status = "applied"
    action.applied_at = datetime.now(timezone.utc)
    justification = dict(action.justification_json)
    justification["human"] = {**justification["human"], "decided_at": action.applied_at.isoformat()}
    action.justification_json = justification
    audit.log_event(
        db,
        actor_id=justification["human"].get("decided_by"),
        event_type="action_applied",
        entity_type="action",
        entity_id=action.id,
        detail={"action_type": action.action_type, "target": action.target},
    )
    events.emit("action_applied", _action_event_payload(action))


def _try_rl_decision(db: Session, alert: Alert, correlation_weight: float) -> dict | None:
    """v2 W5 (POLICY_SOURCE=rl, W5_RL_PREVENTION.md §4): advisory-turned-live
    RL decision for the automatic pipeline. Gracefully degrades to the static
    policy (returns None) if no checkpoint has been trained yet — the
    automatic ingestion pipeline must never crash, or even 500 a single
    alert, just because a researcher hasn't run POST /v2/rl/train first."""
    from app.v2.rl import policy_service

    try:
        return policy_service.decide(db, alert, correlation_weight=correlation_weight)
    except policy_service.PolicyServiceError:
        return None


def create_action(db: Session, alert: Alert, incident: Incident | None = None) -> Action:
    """Automatic pipeline step (SYSTEM_ARCHITECTURE.md §3 stages 6-9:
    correlate->risk->xpe->act|queue|suggest): builds the Justification Object
    and persists the Action before any effect (BR-1), then auto-executes only
    if the gate clears (see `_gate`). `incident` — from
    services/correlation.py — feeds the risk score's correlation term.

    v2 W5: when settings.POLICY_SOURCE == "rl", the *choice of action_type*
    comes from the trained RL policy instead of the static Policy table —
    but safe mode, the approval gate, and rollback/TTL bookkeeping are all
    still the same v1 code paths below, unconditionally. RL only ever makes
    the outcome MORE conservative (its own uncertainty can force approval;
    it can never skip the existing gate)."""
    settings = get_settings()
    flow = db.get(Flow, alert.flow_id)

    corr_weight = correlation.correlation_weight(db, incident) if incident is not None else 0.0
    risk_score = risk.compute_risk(alert, db, correlation_weight=corr_weight)
    band = risk.risk_band(risk_score)
    policy = select_policy(alert, risk_score, db)

    if incident is not None:
        incident.risk_score = max(incident.risk_score, risk_score)

    safe_mode = is_safe_mode(db)
    rl_decision = (
        _try_rl_decision(db, alert, corr_weight) if settings.POLICY_SOURCE == "rl" and not safe_mode else None
    )

    if safe_mode:
        # IPS.md §8: "all actions become SUGGEST_ONLY regardless of policy" —
        # safe mode overrides the action_type itself, not just the approval gate.
        action_type = "SUGGEST_ONLY"
        reversible = True
        ttl_seconds = None
        human_required, initial_status = True, "suggested"
    else:
        forced_action_type = rl_decision["action_type"] if rl_decision is not None else None
        action_type = _resolve_action_type(policy, forced_action_type=forced_action_type)
        reversible = (
            False if action_type in IRREVERSIBLE_ACTION_TYPES else (policy.reversible if policy else True)
        )
        ttl_seconds = settings.ROLLBACK_TTL_SECONDS if reversible else None
        human_required, initial_status = _gate(band, policy, efm=None)
        if rl_decision is not None and rl_decision["deferred_to_human"]:
            # W5_RL_PREVENTION.md §4: "uncertain actions defer to approval" —
            # additive on top of _gate's existing bands, never a relaxation.
            human_required, initial_status = True, "pending"
        if not reversible:
            # BR-4: irreversible actions always require approval regardless of autonomy.
            human_required, initial_status = True, "pending"

    return _persist_action(
        db, alert, flow, risk_score, band, policy, action_type, reversible, ttl_seconds,
        human_required, initial_status, incident=incident, rl_decision=rl_decision,
    )


def create_manual_action(db: Session, alert: Alert, action_type: str, decided_by: str) -> Action:
    """POST /actions/manual (BACKEND.md §4): an analyst explicitly triggers an
    action outside the automatic pipeline. Still builds a Justification Object
    and applies immediately — the triggering human IS the approval."""
    settings = get_settings()
    flow = db.get(Flow, alert.flow_id)

    risk_score = risk.compute_risk(alert, db)
    band = risk.risk_band(risk_score)
    policy = select_policy(alert, risk_score, db)
    resolved_action_type = _resolve_action_type(policy, forced_action_type=action_type)

    reversible = resolved_action_type not in IRREVERSIBLE_ACTION_TYPES
    ttl_seconds = settings.ROLLBACK_TTL_SECONDS if reversible else None

    action = _persist_action(
        db, alert, flow, risk_score, band, policy, resolved_action_type, reversible, ttl_seconds,
        human_required=True, initial_status="pending", commit=False,
    )
    return approve(db, action, decided_by=decided_by)


def _persist_action(
    db: Session,
    alert: Alert,
    flow: Flow,
    risk_score: float,
    band: str,
    policy: Policy | None,
    action_type: str,
    reversible: bool,
    ttl_seconds: int | None,
    human_required: bool,
    initial_status: str,
    commit: bool = True,
    incident: Incident | None = None,
    rl_decision: dict | None = None,
) -> Action:
    action_id = str(uuid.uuid4())
    justification = build_justification(
        action_id, alert, flow, risk_score, band, policy, action_type, reversible, ttl_seconds,
        human_required, db, rl_decision=rl_decision,
    )
    action = Action(
        id=action_id,
        alert_id=alert.id,
        incident_id=incident.id if incident is not None else None,
        policy_id=policy.id if policy is not None else None,
        action_type=action_type,
        target=justification["target"],
        risk_score=risk_score,
        status=initial_status,
        justification_json=justification,
    )
    db.add(action)
    db.flush()
    audit.log_event(
        db,
        actor_id=None,  # system-created (SYSTEM_ARCHITECTURE.md §3 stage 8, no human involved yet)
        event_type="action_created",
        entity_type="action",
        entity_id=action.id,
        detail={"action_type": action_type, "status": initial_status, "risk_band": band},
    )

    if initial_status == "pending":
        # IPS.md §6: "approval_required actions create an approvals row
        # (required=true, decided_by=null)" — queued at pending-time, not
        # only when a human eventually decides.
        db.add(Approval(action_id=action.id, required=True))
        events.emit("new_pending_action", _action_event_payload(action))
    elif initial_status == "suggested":
        events.emit("new_pending_action", _action_event_payload(action))
    elif initial_status == "applied":
        _apply(db, action)

    if commit:
        db.commit()
        db.refresh(action)
    return action


# --- approval workflow (BACKEND.md §4) --------------------------------------


def _find_or_create_approval(db: Session, action: Action) -> Approval:
    """IPS.md §6: pending actions already have a queued approvals row
    (decision=None); "suggested" actions and manual approvals don't, so create
    one on the fly for those."""
    approval = (
        db.query(Approval)
        .filter(Approval.action_id == action.id, Approval.decision.is_(None))
        .first()
    )
    if approval is None:
        approval = Approval(action_id=action.id, required=True)
        db.add(approval)
    return approval


def approve(db: Session, action: Action, decided_by: str) -> Action:
    if action.status not in _TERMINAL_STATUSES:
        raise ValueError(f"Cannot approve action in status={action.status}")
    try:
        _require_complete_justification(db, action)
    except InvalidJustificationError:
        db.commit()  # persist the action_blocked audit event; the action itself is unchanged
        raise

    approval = _find_or_create_approval(db, action)
    approval.decided_by = decided_by
    approval.decision = "approve"
    approval.decided_at = datetime.now(timezone.utc)

    justification = dict(action.justification_json)
    justification["human"] = {
        "required": True,
        "decided_by": decided_by,
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }
    action.justification_json = justification

    audit.log_event(
        db,
        actor_id=decided_by,
        event_type="action_approved",
        entity_type="action",
        entity_id=action.id,
    )
    _apply(db, action)
    db.commit()
    db.refresh(action)
    return action


def reject(db: Session, action: Action, decided_by: str, reason: str | None = None) -> Action:
    if action.status not in _TERMINAL_STATUSES:
        raise ValueError(f"Cannot reject action in status={action.status}")

    approval = _find_or_create_approval(db, action)
    approval.decided_by = decided_by
    approval.decision = "reject"
    approval.reason = reason
    approval.decided_at = datetime.now(timezone.utc)

    justification = dict(action.justification_json)
    justification["human"] = {
        "required": True,
        "decided_by": decided_by,
        "decided_at": datetime.now(timezone.utc).isoformat(),
    }
    action.justification_json = justification
    action.status = "rejected"
    audit.log_event(
        db,
        actor_id=decided_by,
        event_type="action_rejected",
        entity_type="action",
        entity_id=action.id,
        detail={"reason": reason} if reason else None,
    )
    db.commit()
    db.refresh(action)
    return action


def reconcile_after_narration(db: Session, action: Action, flagged: bool) -> None:
    """Called once narration_worker has computed EFM (IPS.md §2 "else use
    policy.autonomy", BR-2), both directions:
    - A "suggested" action with a real effect that turns out flagged is
      upgraded to a genuine approval_required queue entry — "suggested" has
      no formal approval gate, but BR-2 demands one here.
    - A "pending" action is released to auto-apply only if it was held
      *purely* because EFM wasn't known yet at create-time (`_gate`'s
      efm=None branch for an "autonomous" policy) — i.e. its risk band isn't
      itself ambiguous (AMBIGUOUS_RISK_BANDS is a separate, EFM-independent
      reason to require a human, per test_ambiguous_risk_band_forces_
      approval_even_if_autonomous) and EFM now confirms the narrative isn't
      flagged. Irreversible actions are never released here: BR-4 requires
      human approval for them regardless of policy autonomy or EFM.
    Anything else (already applied/rejected/rolled_back, approval_required/
    suggest policy, ambiguous risk, or irreversible) is left alone.
    An action whose Justification Object is no longer complete is never
    released or re-routed here (BR-1); it is held where it is and audited."""
    if not is_valid_justification(action.justification_json):
        audit.log_event(
            db,
            actor_id=None,
            event_type="action_blocked",
            entity_type="action",
            entity_id=action.id,
            detail={"reason": "incomplete_justification", "stage": "reconcile_after_narration"},
        )
        return

    if flagged and action.status == "suggested" and action.action_type != "SUGGEST_ONLY":
        action.status = "pending"
        justification = dict(action.justification_json)
        justification["policy"] = {**justification["policy"], "autonomy": "approval_required"}
        justification["human"] = {**justification["human"], "required": True}
        action.justification_json = justification
        db.add(Approval(action_id=action.id, required=True))
        return

    if (
        not flagged
        and action.status == "pending"
        and action.justification_json["policy"]["autonomy"] == "autonomous"
        and action.justification_json["risk_band"] not in AMBIGUOUS_RISK_BANDS
        and action.justification_json["rollback"]["reversible"]
    ):
        autonomous_apply(db, action)


def autonomous_apply(db: Session, action: Action) -> Action:
    """Called by narration_worker once EFM confirms a "pending" autonomous-
    policy action is trustworthy (IPS.md §2 "else use policy.autonomy"): it
    was only held to approval at create-time because EFM wasn't known yet
    (see `_gate`'s efm=None branch), not because a human needs to weigh in.
    Auto-resolves the queued Approval row (decided_by=None: a system
    decision, not a human one) and applies the action's effect."""
    if action.status != "pending":
        raise ValueError(f"Cannot autonomously apply action in status={action.status}")
    _require_complete_justification(db, action)

    approval = _find_or_create_approval(db, action)
    decided_at = datetime.now(timezone.utc)
    approval.decision = "approve"
    approval.decided_by = None
    approval.decided_at = decided_at

    justification = dict(action.justification_json)
    justification["human"] = {"required": False, "decided_by": None, "decided_at": decided_at.isoformat()}
    action.justification_json = justification

    audit.log_event(
        db,
        actor_id=None,
        event_type="action_approved",
        entity_type="action",
        entity_id=action.id,
        detail={"decided_by": "system:autonomous_policy"},
    )
    _apply(db, action)
    db.commit()
    db.refresh(action)
    return action


def rollback(db: Session, action: Action, executed_by: str | None) -> Action:
    """`executed_by=None` marks a system-initiated rollback (IPS.md §7:
    "Auto-rollback on TTL expiry") rather than an analyst/admin click — there
    is no human user row to attribute it to."""
    if action.status != "applied":
        raise ValueError(f"Cannot rollback action in status={action.status}")
    justification = action.justification_json
    if not justification["rollback"]["reversible"]:
        raise ValueError("Action is irreversible")

    get_enforcer().rollback(db, action)

    ttl_seconds = justification["rollback"]["ttl_seconds"]
    ttl_expires_at = (
        action.applied_at + timedelta(seconds=ttl_seconds)
        if ttl_seconds is not None and action.applied_at is not None
        else None
    )
    db.add(
        Rollback(
            action_id=action.id,
            restore_action=justification["rollback"]["restore_action"],
            executed=True,
            executed_by=executed_by,
            executed_at=datetime.now(timezone.utc),
            ttl_expires_at=ttl_expires_at,
        )
    )
    action.status = "rolled_back"
    audit.log_event(
        db,
        actor_id=executed_by,
        event_type="action_rolled_back",
        entity_type="action",
        entity_id=action.id,
        detail={"restore_action": justification["rollback"]["restore_action"]},
    )
    db.commit()
    db.refresh(action)
    events.emit("action_rolled_back", _action_event_payload(action))
    return action


def expire_ttl_actions(db: Session) -> list[Action]:
    """IPS.md §7: "Auto-rollback on TTL expiry for time-boxed actions."
    Finds every currently-applied, reversible action whose TTL has lapsed
    (`applied_at + ttl_seconds <= now`) and rolls each back as the system
    (`executed_by=None`). Called periodically from main.py's lifespan; also
    callable directly (tests, or an on-demand admin trigger)."""
    # SQLite's plain (non-timezone-aware) DateTime column round-trips
    # `applied_at` as naive even though it was set from an aware
    # datetime.now(timezone.utc) — compare naive-to-naive rather than assume
    # tzinfo survives the DB read.
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    applied_actions = db.query(Action).filter(Action.status == "applied").all()

    expired: list[Action] = []
    for action in applied_actions:
        justification = action.justification_json
        ttl_seconds = justification["rollback"]["ttl_seconds"]
        if not justification["rollback"]["reversible"] or ttl_seconds is None:
            continue
        if action.applied_at is None:
            continue
        applied_at = action.applied_at.replace(tzinfo=None)
        if applied_at + timedelta(seconds=ttl_seconds) <= now:
            expired.append(action)

    return [rollback(db, action, executed_by=None) for action in expired]


# --- E4 export (BACKEND.md /experiments/metrics?exp=E4) --------------------

_REQUIRED_TOP_LEVEL = {
    "action_id",
    "alert_id",
    "action_type",
    "target",
    "risk_score",
    "risk_band",
    "trigger",
    "evidence",
    "policy",
    "narrative",
    "faithfulness",
    "rollback",
    "human",
}
_REQUIRED_TRIGGER = {"detection_model", "predicted_class", "confidence"}
_REQUIRED_EVIDENCE = {"top_features", "attack_technique", "iocs"}
_REQUIRED_POLICY = {"rule_id", "autonomy"}
_REQUIRED_ROLLBACK = {"reversible", "restore_action", "ttl_seconds"}
_REQUIRED_HUMAN = {"required", "decided_by", "decided_at"}


def is_valid_justification(justification: dict) -> bool:
    """Structural completeness check against the AI_CONTRACTS.md §6 schema."""
    if not isinstance(justification, dict) or not _REQUIRED_TOP_LEVEL.issubset(justification):
        return False
    return (
        _REQUIRED_TRIGGER.issubset(justification["trigger"])
        and _REQUIRED_EVIDENCE.issubset(justification["evidence"])
        and _REQUIRED_POLICY.issubset(justification["policy"])
        and _REQUIRED_ROLLBACK.issubset(justification["rollback"])
        and _REQUIRED_HUMAN.issubset(justification["human"])
    )


def compute_e4_metrics(db: Session) -> dict:
    """E4: percent of actions with a valid Justification Object, and rollback
    success rate (IPS.md §10, RESEARCH_PAPER_BLUEPRINT.md E4 row)."""
    actions = db.query(Action).all()
    total = len(actions)
    valid = sum(1 for a in actions if is_valid_justification(a.justification_json))
    valid_justification_rate = valid / total if total else 0.0

    rollback_rows = db.query(Rollback).all()
    rollback_attempts = len(rollback_rows)
    rollback_successes = sum(1 for r in rollback_rows if r.executed)
    rollback_success_rate = rollback_successes / rollback_attempts if rollback_attempts else None

    return {
        "total_actions": total,
        "valid_justification_count": valid,
        "valid_justification_rate": valid_justification_rate,
        "rollback_attempts": rollback_attempts,
        "rollback_success_rate": rollback_success_rate,
    }
