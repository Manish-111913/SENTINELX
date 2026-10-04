/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Action, Alert, ACTION_TYPES } from "../../api";
import { JustificationPanel } from "../JustificationPanel";
import { RecoursePanel } from "../RecoursePanel";
import { RLPanel } from "../RLPanel";
import { ConfirmDialog } from "../ConfirmDialog";
import { EmptyState, ErrorState } from "../FeedbackStates";
import { ShieldCheck, List, Terminal, RefreshCcw } from "lucide-react";

interface ActionsProps {
  initialAlertId?: string;
  onNavigate: (page: string, params?: any) => void;
}

export function Actions({ initialAlertId, onNavigate }: ActionsProps) {
  const [actions, setActions] = useState<Action[]>([]);
  const [alertsById, setAlertsById] = useState<Record<string, Alert>>({});
  const [activeTab, setActiveTab] = useState<"pending" | "all">("pending");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Manual action form — the real backend spawns a manual action from an
  // EXISTING alert (POST /actions/manual {alert_id, action_type}), not a
  // free-text target — there's no way to fabricate a target without one.
  const [showManualForm, setShowManualForm] = useState(false);
  const [recentAlerts, setRecentAlerts] = useState<Alert[]>([]);
  const [manualAlertId, setManualAlertId] = useState(initialAlertId || "");
  const [manualActionType, setManualActionType] = useState<string>(ACTION_TYPES[0]);
  const [manualError, setManualError] = useState<string | null>(null);
  const [manualSubmitting, setManualSubmitting] = useState(false);

  const [confirmApproveId, setConfirmApproveId] = useState<string | null>(null);
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [confirmRollbackId, setConfirmRollbackId] = useState<string | null>(null);

  const loadActions = async () => {
    setLoading(true);
    try {
      const page = await api.getActions({ limit: 200 });
      setActions(page.items);
      setError(null);

      const uniqueAlertIds = Array.from(new Set(page.items.map((a) => a.alert_id)));
      const fetched = await Promise.all(
        uniqueAlertIds.map((id) => api.getAlert(id).catch(() => null))
      );
      const map: Record<string, Alert> = {};
      fetched.forEach((a) => {
        if (a) map[a.id] = a;
      });
      setAlertsById(map);
    } catch (e: any) {
      setError(e.message || "Couldn't load actions.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadActions();
    if (initialAlertId) {
      setShowManualForm(true);
      setManualAlertId(initialAlertId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialAlertId]);

  useEffect(() => {
    if (!showManualForm) return;
    api
      .getAlerts({ limit: 30 })
      .then((page) => setRecentAlerts(page.items))
      .catch(() => setRecentAlerts([]));
  }, [showManualForm]);

  const handleApprove = async () => {
    if (!confirmApproveId) return;
    try {
      const updated = await api.approveAction(confirmApproveId);
      setActions((prev) => prev.map((a) => (a.id === confirmApproveId ? updated : a)));
    } catch (e) {
      console.error(e);
    } finally {
      setConfirmApproveId(null);
    }
  };

  const handleReject = async () => {
    if (!rejectId || !rejectReason.trim()) return;
    try {
      const updated = await api.rejectAction(rejectId, rejectReason);
      setActions((prev) => prev.map((a) => (a.id === rejectId ? updated : a)));
    } catch (e) {
      console.error(e);
    } finally {
      setRejectId(null);
      setRejectReason("");
    }
  };

  const handleRollback = async () => {
    if (!confirmRollbackId) return;
    try {
      const updated = await api.rollbackAction(confirmRollbackId);
      setActions((prev) => prev.map((a) => (a.id === confirmRollbackId ? updated : a)));
    } catch (e) {
      console.error(e);
    } finally {
      setConfirmRollbackId(null);
    }
  };

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualAlertId.trim()) {
      setManualError("Select an alert to trigger this action against.");
      return;
    }
    if (manualSubmitting) return;
    setManualSubmitting(true);
    try {
      const action = await api.createManualAction(manualAlertId, manualActionType);
      setActions((prev) => [action, ...prev]);
      const alert = await api.getAlert(manualAlertId).catch(() => null);
      if (alert) setAlertsById((prev) => ({ ...prev, [alert.id]: alert }));
      setShowManualForm(false);
      setManualAlertId("");
      setManualError(null);
    } catch (err: any) {
      setManualError(err.message || "Couldn't dispatch manual action.");
    } finally {
      setManualSubmitting(false);
    }
  };

  const findAction = (id: string | null) => actions.find((a) => a.id === id) || null;

  const getApproveEffectText = () => {
    const act = findAction(confirmApproveId);
    if (!act) return "";
    const ttl = act.justification_json.rollback.ttl_seconds;
    return `This will apply ${act.action_type.replace(/_/g, " ")} on ${act.target}.${
      act.justification_json.rollback.reversible ? ` Reversible${ttl ? ` for ${Math.round(ttl / 60)}m.` : "."}` : " This is irreversible."
    }`;
  };

  const filteredActions = actions.filter((act) => (activeTab === "pending" ? act.status === "pending" : true));

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="actions-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load actions" message={error} onRetry={loadActions} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="actions-view-main">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">Remediation Control Center</h1>
          <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
            Authorize or rollback network mitigation policies and dispatch manual interventions
          </p>
        </div>
        <button
          onClick={() => setShowManualForm(true)}
          className="px-4 py-2 bg-green-500/10 hover:bg-green-500/20 border border-console-positive text-console-positive rounded font-mono text-xs font-bold uppercase tracking-wider transition-colors"
          id="trigger-manual-action-button"
        >
          Dispatch Manual Action
        </button>
      </div>

      {showManualForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs">
          <div className="w-full max-w-lg bg-console-panel border border-console-border rounded-md overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between p-4 bg-console-header-bg border-b border-console-border">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Terminal className="w-4 h-4 text-console-accent" />
                Dispatch Manual Mitigation Payload
              </span>
              <button onClick={() => setShowManualForm(false)} className="text-console-muted hover:text-console-text font-bold">
                ✕
              </button>
            </div>

            <form onSubmit={handleManualSubmit} className="p-5 space-y-4">
              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Target Alert</label>
                <select
                  value={manualAlertId}
                  onChange={(e) => setManualAlertId(e.target.value)}
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                >
                  <option value="">Select a recent alert…</option>
                  {recentAlerts.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.predicted_class} — {a.src_ip} ({a.id.slice(0, 8)})
                    </option>
                  ))}
                </select>
                <p className="text-[10px] text-console-muted">Every action is built from a real, already-detected alert — there's no synthetic target.</p>
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Action Type</label>
                <select
                  value={manualActionType}
                  onChange={(e) => setManualActionType(e.target.value)}
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                >
                  {ACTION_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
              </div>

              {manualError && <p className="text-xs text-console-critical font-mono">{manualError}</p>}

              <div className="p-3 bg-console-accent-dim border border-console-border rounded text-[11px] font-sans text-console-muted leading-relaxed">
                <span className="text-console-positive font-bold">AUDIT:</span> Manual actions dispatched via SENTINELX are logged to the immutable audit trail and apply immediately — the triggering operator IS the approval.
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-console-border">
                <button type="button" onClick={() => setShowManualForm(false)} className="px-4 py-1.5 rounded bg-console-bg border border-console-border text-xs font-mono font-bold uppercase text-console-muted hover:text-console-text transition-colors">
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={manualSubmitting}
                  className="px-4 py-1.5 rounded bg-green-500/10 hover:bg-green-500/20 border border-console-positive text-console-positive text-xs font-mono font-bold uppercase transition-colors disabled:opacity-50 disabled:cursor-wait"
                >
                  {manualSubmitting ? "Dispatching…" : "Dispatch Mitigation"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      <div className="flex border-b border-console-border gap-2">
        <button
          onClick={() => setActiveTab("pending")}
          className={`px-4 py-2 font-display text-xs font-bold uppercase tracking-wider border-b-2 -mb-[2px] transition-all flex items-center gap-1.5 ${
            activeTab === "pending" ? "border-console-accent text-console-text" : "border-transparent text-console-muted hover:text-console-text"
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          Pending approvals ({actions.filter((a) => a.status === "pending").length})
        </button>
        <button
          onClick={() => setActiveTab("all")}
          className={`px-4 py-2 font-display text-xs font-bold uppercase tracking-wider border-b-2 -mb-[2px] transition-all flex items-center gap-1.5 ${
            activeTab === "all" ? "border-console-accent text-console-text" : "border-transparent text-console-muted hover:text-console-text"
          }`}
        >
          <List className="w-4 h-4" />
          All actions ({actions.length})
        </button>
      </div>

      {filteredActions.length === 0 ? (
        <EmptyState
          title={`No ${activeTab === "pending" ? "Pending Approvals" : "Mitigation Actions"} Active`}
          description={
            activeTab === "pending"
              ? "All staged security responses have been authorized or rejected. High-risk network alerts will trigger new staging files here."
              : "Remediation archive is empty. Detections or manual interventions will create mitigation histories."
          }
        />
      ) : (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start" id="actions-deck">
          {filteredActions.map((action) => {
            const alert = alertsById[action.alert_id];
            return (
              <div key={action.id} className="space-y-4">
              <JustificationPanel
                alertId={action.alert_id}
                predictedClass={action.justification_json.trigger.predicted_class}
                confidence={action.justification_json.trigger.confidence}
                severity={alert?.severity ?? 0}
                status={action.status}
                justification={action.justification_json}
                onNavigate={onNavigate}
                footerActions={
                  <div className="flex w-full justify-between items-center text-xs font-mono">
                    <span className="text-console-muted">STAGED {new Date(action.created_at).toLocaleTimeString()}</span>

                    <div className="flex gap-2">
                      {action.status === "pending" && (
                        <>
                          <button
                            onClick={() => {
                              setRejectId(action.id);
                              setRejectReason("");
                            }}
                            className="px-3 py-1.5 bg-red-500/10 hover:bg-red-500/20 border border-console-critical text-console-critical rounded font-bold uppercase tracking-wide cursor-pointer"
                          >
                            Reject Mitigation
                          </button>
                          <button
                            onClick={() => setConfirmApproveId(action.id)}
                            className="px-3 py-1.5 bg-green-500/10 hover:bg-green-500/20 border border-console-positive text-console-positive rounded font-bold uppercase tracking-wide cursor-pointer"
                          >
                            Approve &amp; Apply
                          </button>
                        </>
                      )}

                      {action.status === "applied" && (
                        <button
                          onClick={() => setConfirmRollbackId(action.id)}
                          className="px-3 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-console-accent rounded font-bold uppercase tracking-wide flex items-center gap-1 cursor-pointer"
                        >
                          <RefreshCcw className="w-3.5 h-3.5" />
                          Rollback
                        </button>
                      )}
                    </div>
                  </div>
                }
              />
              <RecoursePanel alertId={action.alert_id} initialRecourse={action.justification_json.recourse} />
              <RLPanel alertId={action.alert_id} />
              </div>
            );
          })}
        </div>
      )}

      <ConfirmDialog
        isOpen={confirmApproveId !== null}
        title="Authorize Remediation Policy"
        description={getApproveEffectText()}
        confirmText="Approve & Deploy"
        cancelText="Abort"
        onConfirm={handleApprove}
        onCancel={() => setConfirmApproveId(null)}
      />

      <ConfirmDialog
        isOpen={confirmRollbackId !== null}
        title="Revoke Applied Mitigation"
        description={`This will immediately undo the active mitigation applied against target: ${findAction(confirmRollbackId)?.target ?? ""}.`}
        confirmText="Confirm Rollback"
        cancelText="Cancel"
        isDestructive={true}
        onConfirm={handleRollback}
        onCancel={() => setConfirmRollbackId(null)}
      />

      <ConfirmDialog
        isOpen={rejectId !== null}
        title="Reject Remediation staging"
        description="To reject automated staged mitigation, you MUST document the operator reasoning for the audit log."
        confirmText="Reject Policy"
        cancelText="Cancel"
        isDestructive={true}
        onConfirm={handleReject}
        onCancel={() => setRejectId(null)}
        confirmDisabled={!rejectReason.trim()}
      >
        <div className="space-y-1 mt-2">
          <label className="block font-mono text-[9px] text-console-muted uppercase tracking-wider font-bold">Audit Reject Reason (Required)</label>
          <textarea
            required
            rows={3}
            value={rejectReason}
            onChange={(e) => setRejectReason(e.target.value)}
            placeholder="e.g., False positive, source IP verified as local staging crawler host."
            className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text placeholder-console-muted focus:outline-none focus:ring-1 focus:ring-console-critical font-sans"
          />
        </div>
      </ConfirmDialog>
    </div>
  );
}
