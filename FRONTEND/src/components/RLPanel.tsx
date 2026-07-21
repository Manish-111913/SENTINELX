/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState } from "react";
import { Cpu, Loader2, ShieldAlert, AlertTriangle } from "lucide-react";
import { api, PolicyComparison, ApiError } from "../api";

interface RLPanelProps {
  alertId: string;
}

export function RLPanel({ alertId }: RLPanelProps) {
  const [comparison, setComparison] = useState<PolicyComparison | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleCompare = async () => {
    setLoading(true);
    setError(null);
    try {
      setComparison(await api.getPolicyComparison(alertId));
    } catch (e: any) {
      setError(e instanceof ApiError ? e.message : "Couldn't compare RL vs static policy.");
    } finally {
      setLoading(false);
    }
  };

  const rewardBars = comparison
    ? [
        { label: "Containment", value: comparison.rl_reason.containment, color: "#3FB950" },
        { label: "Disruption", value: comparison.rl_reason.collateral_disruption, color: "#F85149" },
        { label: "False-block cost", value: comparison.rl_reason.false_block_cost, color: "#D29922" },
        { label: "Latency", value: comparison.rl_reason.latency_penalty, color: "#7D8CA0" },
      ]
    : [];
  const maxVal = Math.max(0.01, ...rewardBars.map((b) => b.value));

  return (
    <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-3" id={`rl-panel-${alertId}`}>
      <div className="flex items-center justify-between border-b border-console-border pb-2">
        <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5">
          <Cpu className="w-4 h-4 text-console-accent" />
          RL Decision (W5)
        </h3>
        {comparison && <span className="text-[9px] font-mono text-console-muted">{comparison.checkpoint_version}</span>}
      </div>

      {error && <p className="text-xs text-console-critical font-mono">{error}</p>}

      {!comparison && (
        <div className="space-y-2.5">
          <p className="text-xs text-console-muted italic">No RL comparison run for this alert yet.</p>
          <button
            onClick={handleCompare}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-console-accent rounded font-mono text-xs font-bold uppercase tracking-wider disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Cpu className="w-3.5 h-3.5" />}
            {loading ? "Running policy…" : "Compare RL vs Static"}
          </button>
        </div>
      )}

      {comparison && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div className="p-2.5 rounded bg-console-header-bg border border-console-border">
              <span className="text-[9px] uppercase font-mono text-console-muted block">Static (v1)</span>
              <span className="font-mono text-sm font-bold text-console-text">{comparison.static_action_type.replace(/_/g, " ")}</span>
            </div>
            <div className="p-2.5 rounded bg-console-header-bg border border-console-accent/40">
              <span className="text-[9px] uppercase font-mono text-console-accent block">RL Policy</span>
              <span className="font-mono text-sm font-bold text-console-text">{comparison.rl_action_type.replace(/_/g, " ")}</span>
            </div>
          </div>

          {comparison.safe_mode_overrode_rl && (
            <div className="flex items-start gap-2 p-2 rounded bg-amber-500/10 border border-console-warning/20">
              <ShieldAlert className="w-3.5 h-3.5 text-console-warning shrink-0 mt-0.5" />
              <p className="text-[11px] text-console-text">Safe mode overrode the RL policy's raw pick — forced to SUGGEST_ONLY (IPS.md §8).</p>
            </div>
          )}

          {comparison.deferred_to_human && (
            <div className="flex items-start gap-2 p-2 rounded bg-amber-500/10 border border-console-warning/20">
              <AlertTriangle className="w-3.5 h-3.5 text-console-warning shrink-0 mt-0.5" />
              <p className="text-[11px] text-console-text">
                <span className="font-semibold text-console-warning">Deferred to human:</span> uncertainty (
                {(comparison.uncertainty * 100).toFixed(0)}%) exceeded the confidence threshold — never silently auto-enforced.
              </p>
            </div>
          )}

          <div className="space-y-1.5">
            <span className="font-mono text-[10px] uppercase text-console-muted tracking-wider block">Reward decomposition (why this action)</span>
            {rewardBars.map((b) => (
              <div key={b.label} className="flex items-center gap-2">
                <span className="w-28 shrink-0 text-[10px] font-mono text-console-muted">{b.label}</span>
                <div className="flex-1 h-3.5 bg-console-bg border border-console-border rounded-full overflow-hidden">
                  <div
                    className="h-full rounded-full"
                    style={{ width: `${Math.max(0, Math.min(100, (b.value / maxVal) * 100))}%`, backgroundColor: b.color }}
                  />
                </div>
                <span className="w-12 text-right text-[10px] font-mono font-bold text-console-text">{b.value.toFixed(2)}</span>
              </div>
            ))}
            <div className="flex items-center justify-between pt-1.5 border-t border-console-border text-[10px] font-mono">
              <span className="text-console-muted uppercase">Total reward</span>
              <span className={`font-bold ${comparison.rl_reason.total >= 0 ? "text-console-positive" : "text-console-critical"}`}>
                {comparison.rl_reason.total.toFixed(3)}
              </span>
            </div>
          </div>

          <div className="flex items-center justify-between text-[10px] font-mono text-console-muted pt-1.5 border-t border-console-border">
            <span>Uncertainty</span>
            <span className={comparison.uncertainty >= 0.85 ? "text-console-warning font-bold" : "text-console-text"}>
              {(comparison.uncertainty * 100).toFixed(0)}%
            </span>
          </div>

          <button onClick={handleCompare} disabled={loading} className="text-[10px] font-mono text-console-muted hover:text-console-accent uppercase tracking-wider">
            {loading ? "Re-running…" : "Recompute"}
          </button>
        </div>
      )}
    </div>
  );
}
