/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, User, ATTACK_CLASSES } from "../../api";
import { SafeModeIndicator } from "../StatusIndicator";
import { ErrorState } from "../FeedbackStates";
import { Sliders, Shield, Users, Gauge, Info } from "lucide-react";

export function AdminPage() {
  const [safeMode, setSafeMode] = useState(false);
  const [thresholds, setThresholds] = useState<Record<string, number>>({});
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saveMessage, setSaveMessage] = useState<string | null>(null);

  const loadAdminConfig = async () => {
    setLoading(true);
    try {
      const [mode, thres] = await Promise.all([api.getSafeMode(), api.getThresholds()]);
      setSafeMode(mode);
      setThresholds(thres);
      setCurrentUser(api.getCurrentUser());
      setError(null);
    } catch (e: any) {
      setError(e.message || "Couldn't load admin config.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAdminConfig();
  }, []);

  const handleToggleSafeMode = async () => {
    if (!confirm(`${safeMode ? "Disable" : "Enable"} safe mode? This affects the whole platform immediately.`)) return;
    try {
      setSafeMode(await api.setSafeMode(!safeMode));
    } catch (e) {
      console.error(e);
    }
  };

  const handleThresholdChange = (key: string, value: number) => {
    setThresholds((prev) => ({ ...prev, [key]: value }));
  };

  const handleSaveThresholds = async () => {
    try {
      await api.setThresholds(thresholds);
      setSaveMessage("Classification thresholds saved.");
      setTimeout(() => setSaveMessage(null), 3000);
    } catch (e) {
      console.error(e);
    }
  };

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="admin-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load admin config" message={error} onRetry={loadAdminConfig} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="admin-view-main">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">SENTINELX Command Registry</h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Modify global safety protocols and adjust detection thresholds
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-7 space-y-6">
          {/* Safe Mode */}
          <div className="bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-4">
            <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
              <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Shield className="w-4.5 h-4.5 text-[#3FB950]" />
                Automated Execution Override (Safe Mode)
              </h2>
            </div>

            <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-4 rounded bg-[#0F1620] border border-[#253346]">
              <div className="space-y-1 max-w-md">
                <span className="font-mono text-[10px] text-console-muted block uppercase tracking-wider">ACTIVE CONFIGURATION STATE:</span>
                <p className="text-xs text-[#E6EDF3] leading-relaxed">
                  {safeMode ? (
                    <span>
                      <strong>Human-in-the-Loop Enforced.</strong> All actions — including ones already pending — are forced to suggestions until an operator toggles this off.
                    </span>
                  ) : (
                    <span>
                      <strong className="text-console-critical">Safe mode is OFF.</strong> Policies with autonomy=autonomous will apply automatically once EFM confirms a faithful narrative.
                    </span>
                  )}
                </p>
              </div>
              <div className="shrink-0">
                <SafeModeIndicator active={safeMode} onToggle={handleToggleSafeMode} interactive={true} />
              </div>
            </div>
          </div>

          {/* Thresholds */}
          <div className="bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-4">
            <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
              <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Sliders className="w-4.5 h-4.5 text-[#4C8DFF]" />
                Per-Class Alert Thresholds
              </h2>
            </div>

            <p className="font-sans text-xs text-console-muted">
              Minimum confidence required to raise an alert for each class (IDS.md §4). Lower thresholds catch more true positives at the cost of more false positives.
            </p>

            <div className="space-y-4 bg-[#0F1620] p-4 border border-[#253346] rounded-md">
              {ATTACK_CLASSES.map((threatClass) => (
                <div key={threatClass} className="space-y-1.5">
                  <div className="flex justify-between items-center text-xs font-mono">
                    <span className="text-[#E6EDF3] font-bold">{threatClass}</span>
                    <span className="text-[#4C8DFF] font-bold">{((thresholds[threatClass] ?? 0.5) * 100).toFixed(0)}%</span>
                  </div>
                  <div className="flex items-center gap-4">
                    <input
                      type="range"
                      min="0.00"
                      max="1.00"
                      step="0.01"
                      value={thresholds[threatClass] ?? 0.5}
                      onChange={(e) => handleThresholdChange(threatClass, Number(e.target.value))}
                      className="grow accent-[#4C8DFF] bg-[#182230] h-1.5 rounded-lg cursor-pointer"
                    />
                    <input
                      type="number"
                      min="0.00"
                      max="1.00"
                      step="0.01"
                      value={thresholds[threatClass] ?? 0.5}
                      onChange={(e) => handleThresholdChange(threatClass, Number(e.target.value))}
                      className="w-20 p-1 bg-[#0F1620] border border-[#253346] rounded font-mono text-xs text-center text-[#E6EDF3] focus:outline-none focus:ring-1 focus:ring-[#4C8DFF]"
                    />
                  </div>
                </div>
              ))}

              <div className="pt-3 border-t border-[#1f2b3b] flex justify-between items-center">
                {saveMessage && <span className="text-[11px] font-mono text-console-positive">{saveMessage}</span>}
                <button onClick={handleSaveThresholds} className="ml-auto px-4 py-1.5 bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] text-white rounded font-mono text-xs font-bold uppercase tracking-wider transition-colors cursor-pointer">
                  Commit Thresholds
                </button>
              </div>
            </div>
          </div>

          {/* Operator registry — honest "not implemented" notice */}
          <div className="bg-console-panel border border-[#253346] rounded-md overflow-hidden shadow-md" id="admin-users-panel">
            <div className="p-3.5 bg-[#121a25] border-b border-[#253346] flex items-center justify-between">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Users className="w-4 h-4 text-[#4C8DFF]" />
                Registered Operators
              </span>
            </div>
            <div className="p-4 space-y-3">
              {currentUser && (
                <div className="p-3 bg-[#0F1620] border border-[#253346] rounded text-xs font-mono flex items-center justify-between">
                  <span className="text-console-text">{currentUser.email}</span>
                  <span className="text-console-accent uppercase font-bold">{currentUser.role} (you)</span>
                </div>
              )}
              <div className="p-3 bg-[#131b26] border border-[#253346] rounded text-[11px] font-sans text-console-muted flex gap-2">
                <Info className="w-4 h-4 text-console-muted shrink-0 mt-0.5" />
                <p>
                  User management isn't available yet — the backend has no <code className="font-mono text-console-accent">/admin/users</code> endpoint. Additional operator accounts must be created directly against the database for now.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-5 space-y-6">
          <div className="bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-4">
            <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
              <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Gauge className="w-4.5 h-4.5 text-[#D29922]" />
                Model Pipeline Health &amp; Drift
              </h2>
            </div>
            <div className="p-3 bg-[#131b26] border border-[#253346] rounded text-[11px] font-sans text-console-muted flex gap-2">
              <Info className="w-4 h-4 text-console-muted shrink-0 mt-0.5" />
              <p>
                Drift monitoring isn't implemented yet — AI_MODELS.md §1.5 names it as a supporting (non-core) feature and the backend has no <code className="font-mono text-console-accent">/admin/drift</code> endpoint. Re-run <code className="font-mono text-console-accent">train.py</code> periodically and compare E1 metrics as a manual substitute for now.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
