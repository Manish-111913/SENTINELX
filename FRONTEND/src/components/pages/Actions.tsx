/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Action } from "../../api";
import { JustificationPanel } from "../JustificationPanel";
import { ConfirmDialog } from "../ConfirmDialog";
import { EmptyState } from "../FeedbackStates";
import { PlayCircle, ShieldCheck, List, ShieldX, Terminal, RefreshCcw } from "lucide-react";

interface ActionsProps {
  initialTargetIp?: string;
  initialAlertClass?: string;
  onNavigate: (page: string, params?: any) => void;
}

export function Actions({ initialTargetIp, initialAlertClass, onNavigate }: ActionsProps) {
  const [actions, setActions] = useState<Action[]>([]);
  const [activeTab, setActiveTab] = useState<"pending" | "all">("pending");
  const [loading, setLoading] = useState(true);

  // Manual Form State
  const [showManualForm, setShowManualForm] = useState(false);
  const [manualType, setManualType] = useState("IP Block");
  const [manualTarget, setManualTarget] = useState(initialTargetIp || "");
  const [manualPolicy, setManualPolicy] = useState("");

  // Dialog / State controllers
  const [confirmApproveId, setConfirmApproveId] = useState<string | null>(null);
  const [rejectId, setRejectId] = useState<string | null>(null);
  const [rejectReason, setRejectReason] = useState("");
  const [confirmRollbackId, setConfirmRollbackId] = useState<string | null>(null);

  const loadActions = async () => {
    try {
      const data = await api.getActions();
      setActions(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadActions();
    if (initialTargetIp) {
      setShowManualForm(true);
    }
  }, [initialTargetIp]);

  const handleApprove = async () => {
    if (!confirmApproveId) return;
    try {
      const updated = await api.approveAction(confirmApproveId);
      setActions(prev => prev.map(a => a.id === confirmApproveId ? updated : a));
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
      setActions(prev => prev.map(a => a.id === rejectId ? updated : a));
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
      setActions(prev => prev.map(a => a.id === confirmRollbackId ? updated : a));
    } catch (e) {
      console.error(e);
    } finally {
      setConfirmRollbackId(null);
    }
  };

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualTarget.trim()) return;
    try {
      const action = await api.createManualAction({
        type: manualType,
        target: manualTarget,
        policy: manualPolicy || "POL-OPERATOR-MANUAL"
      });
      setActions(prev => [action, ...prev]);
      setShowManualForm(false);
      setManualTarget("");
      setManualPolicy("");
    } catch (e) {
      console.error(e);
    }
  };

  const getApproveEffectText = () => {
    const act = actions.find(a => a.id === confirmApproveId);
    if (!act) return "";
    return `This will block ${act.target}. Reversible for 1 hour.`;
  };

  // Filter actions based on tab
  const filteredActions = actions.filter(act => {
    if (activeTab === "pending") return act.status === "pending";
    return true; // all
  });

  const getTargetActionTarget = () => {
    const act = actions.find(a => a.id === confirmApproveId);
    return act ? act.target : "";
  };

  const getTargetRollbackTarget = () => {
    const act = actions.find(a => a.id === confirmRollbackId);
    return act ? act.target : "";
  };

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="actions-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="actions-view-main">
      {/* Page Title */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
            Remediation Control Center
          </h1>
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

      {/* Manual Intervention Modal Form */}
      {showManualForm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/70 backdrop-blur-xs">
          <div className="w-full max-w-lg bg-console-panel border border-console-border rounded-md overflow-hidden shadow-2xl">
            <div className="flex items-center justify-between p-4 bg-console-header-bg border-b border-console-border">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Terminal className="w-4 h-4 text-console-accent" />
                Dispatch Manual Mitigation Payload
              </span>
              <button 
                onClick={() => setShowManualForm(false)}
                className="text-console-muted hover:text-console-text font-bold"
              >
                ✕
              </button>
            </div>
            
            <form onSubmit={handleManualSubmit} className="p-5 space-y-4">
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1">
                  <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                    Mitigation Type
                  </label>
                  <select
                    value={manualType}
                    onChange={e => setManualType(e.target.value)}
                    className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                  >
                    <option value="IP Block">IP Block (ACL)</option>
                    <option value="Process Termination">Process Termination</option>
                    <option value="Credential Revocation">Credential Revocation</option>
                    <option value="Host Isolation">Host Network Isolation</option>
                  </select>
                </div>

                <div className="space-y-1">
                  <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                    Trigger Policy ID
                  </label>
                  <input
                    type="text"
                    value={manualPolicy}
                    onChange={e => setManualPolicy(e.target.value)}
                    placeholder="POL-MANUAL-ACL-01"
                    className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                  />
                </div>
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Target Entity
                </label>
                <input
                  type="text"
                  required
                  value={manualTarget}
                  onChange={e => setManualTarget(e.target.value)}
                  placeholder="e.g. 192.168.10.4 or proc_malicious.exe"
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                />
              </div>

              <div className="p-3 bg-console-accent-dim border border-console-border rounded text-[11px] font-sans text-console-muted leading-relaxed">
                <span className="text-console-positive font-bold">REVERSAL PROTOCOL:</span> All manual actions dispatched via SENTINELX register under immutable operator audit logs and are reversible instantly via rollback controls.
              </div>

              <div className="flex justify-end gap-2 pt-2 border-t border-console-border">
                <button
                  type="button"
                  onClick={() => setShowManualForm(false)}
                  className="px-4 py-1.5 rounded bg-console-bg border border-console-border text-xs font-mono font-bold uppercase text-console-muted hover:text-console-text transition-colors"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-4 py-1.5 rounded bg-green-500/10 hover:bg-green-500/20 border border-console-positive text-console-positive text-xs font-mono font-bold uppercase transition-colors"
                >
                  Dispatch Mitigation
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex border-b border-console-border gap-2">
        <button
          onClick={() => setActiveTab("pending")}
          className={`px-4 py-2 font-display text-xs font-bold uppercase tracking-wider border-b-2 -mb-[2px] transition-all flex items-center gap-1.5 ${
            activeTab === "pending"
              ? "border-console-accent text-console-text"
              : "border-transparent text-console-muted hover:text-console-text"
          }`}
        >
          <ShieldCheck className="w-4 h-4" />
          Pending approvals ({actions.filter(a => a.status === "pending").length})
        </button>
        <button
          onClick={() => setActiveTab("all")}
          className={`px-4 py-2 font-display text-xs font-bold uppercase tracking-wider border-b-2 -mb-[2px] transition-all flex items-center gap-1.5 ${
            activeTab === "all"
              ? "border-console-accent text-console-text"
              : "border-transparent text-console-muted hover:text-console-text"
          }`}
        >
          <List className="w-4 h-4" />
          All actions ({actions.length})
        </button>
      </div>

      {/* Content display */}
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
          {filteredActions.map(action => (
            <JustificationPanel
              key={action.id}
              actionId={action.id}
              type={action.type}
              target={action.target}
              riskScore={action.riskScore}
              riskBand={action.riskBand}
              evidence={action.evidence}
              technique={action.technique}
              narrative={action.narrative}
              efm={action.efm}
              rollbackInfo={action.rollbackInfo}
              policy={action.policy}
              autonomy={action.autonomy}
              status={action.status}
              footerActions={
                <div className="flex w-full justify-between items-center text-xs font-mono">
                  <span className="text-console-muted">STAGED {new Date(action.timestamp).toLocaleTimeString()}</span>
                  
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
                          Approve & Apply
                        </button>
                      </>
                    )}

                    {(action.status === "applied" || action.status === "approved") && (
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
          ))}
        </div>
      )}

      {/* CONFIRMATION DIALOGS */}

      {/* Approval Confirm */}
      <ConfirmDialog
        isOpen={confirmApproveId !== null}
        title="Authorize Remediation Policy"
        description={getApproveEffectText()}
        confirmText="Approve & Deploy"
        cancelText="Abort"
        onConfirm={handleApprove}
        onCancel={() => setConfirmApproveId(null)}
      />

      {/* Rollback Confirm */}
      <ConfirmDialog
        isOpen={confirmRollbackId !== null}
        title="Revoke Applied Mitigation"
        description={`This will immediately undo active security policies applied against target: ${getTargetRollbackTarget()}. Traffic and process limitations will be restored to default segment behaviors.`}
        confirmText="Confirm Rollback"
        cancelText="Cancel"
        isDestructive={true}
        onConfirm={handleRollback}
        onCancel={() => setConfirmRollbackId(null)}
      />

      {/* Reject Modal with Textarea Reason (C1 constraint: reason required) */}
      <ConfirmDialog
        isOpen={rejectId !== null}
        title="Reject Remediation staging"
        description="To reject automated staged mitigation, you MUST document the operator reasoning or specify classifier hallucination for analytical audit logs."
        confirmText="Reject Policy"
        cancelText="Cancel"
        isDestructive={true}
        onConfirm={handleReject}
        onCancel={() => setRejectId(null)}
        confirmDisabled={!rejectReason.trim()}
      >
        <div className="space-y-1 mt-2">
          <label className="block font-mono text-[9px] text-console-muted uppercase tracking-wider font-bold">
            Audit Reject Reason (Required)
          </label>
          <textarea
            required
            rows={3}
            value={rejectReason}
            onChange={e => setRejectReason(e.target.value)}
            placeholder="e.g., False positive, source IP verified as local staging crawler host."
            className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text placeholder-console-muted focus:outline-none focus:ring-1 focus:ring-console-critical font-sans"
          />
        </div>
      </ConfirmDialog>

    </div>
  );
}
