/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { Wand2, Loader2, CheckCircle2, XCircle } from "lucide-react";
import { api, Recourse, CounterfactualEntry, ApiError } from "../api";

interface RecoursePanelProps {
  alertId: string;
  /** If the caller already has the Justification Object loaded (e.g. from
   * JustificationPanel's own fetch), pass its `recourse` block so this panel
   * doesn't need a redundant round trip when it's already known. */
  initialRecourse?: Recourse | null;
}

function describeEntry(entry: CounterfactualEntry): string {
  if (entry.to_below != null) return `${entry.feature} < ${entry.to_below.toFixed(2)}`;
  if (entry.to_above != null) return `${entry.feature} > ${entry.to_above.toFixed(2)}`;
  return entry.feature;
}

export function RecoursePanel({ alertId, initialRecourse }: RecoursePanelProps) {
  const [recourse, setRecourse] = useState<Recourse | null>(initialRecourse ?? null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setRecourse(initialRecourse ?? null);
    setError(null);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alertId]);

  const handleCompute = async () => {
    setLoading(true);
    setError(null);
    try {
      setRecourse(await api.getRecourse(alertId));
    } catch (e: any) {
      setError(e instanceof ApiError ? e.message : "Couldn't compute recourse.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-3" id={`recourse-panel-${alertId}`}>
      <div className="flex items-center justify-between border-b border-console-border pb-2">
        <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5">
          <Wand2 className="w-4 h-4 text-console-accent" />
          What Would Change This? (W3)
        </h3>
        {recourse && (
          <button
            onClick={handleCompute}
            disabled={loading}
            className="text-[10px] font-mono text-console-muted hover:text-console-accent uppercase tracking-wider disabled:opacity-40"
          >
            Recompute
          </button>
        )}
      </div>

      {error && <p className="text-xs text-console-critical font-mono">{error}</p>}

      {!recourse && (
        <div className="space-y-2.5">
          <p className="text-xs text-console-muted italic">No recourse computed for this alert yet.</p>
          <button
            onClick={handleCompute}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-console-accent rounded font-mono text-xs font-bold uppercase tracking-wider disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Wand2 className="w-3.5 h-3.5" />}
            {loading ? "Searching for a counterfactual…" : "Compute recourse"}
          </button>
        </div>
      )}

      {recourse && (
        <div className="space-y-3">
          <div
            className={`p-2.5 rounded border text-xs ${
              recourse.validity
                ? "bg-emerald-500/10 border-console-positive/30"
                : "bg-amber-500/10 border-console-warning/30"
            }`}
          >
            <p className="text-console-text leading-relaxed">{recourse.note}</p>
          </div>

          {recourse.counterfactual.length > 0 && (
            <div className="space-y-1.5">
              <span className="font-mono text-[10px] uppercase text-console-muted tracking-wider block">
                Counterfactual — minimal change to reach BENIGN
              </span>
              <ul className="space-y-1">
                {recourse.counterfactual.map((entry, i) => (
                  <li
                    key={i}
                    className="flex items-center justify-between text-xs font-mono bg-console-header-bg border border-console-border rounded px-2 py-1.5"
                  >
                    <span className="text-console-text">{describeEntry(entry)}</span>
                    <span className="text-console-muted">was {entry.from.toFixed(2)}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {recourse.contrastive_absent.length > 0 && (
            <div className="space-y-1.5">
              <span className="font-mono text-[10px] uppercase text-console-muted tracking-wider block">
                Contrastive — absence alone would clear the label
              </span>
              <div className="flex flex-wrap gap-1.5">
                {recourse.contrastive_absent.map((f) => (
                  <span key={f} className="text-[10px] font-mono px-2 py-1 rounded bg-console-bg border border-console-border text-console-text">
                    {f}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-4 pt-2 border-t border-console-border text-[10px] font-mono text-console-muted">
            <span>
              Features changed: <span className="text-console-text font-bold">{recourse.num_features_changed}</span>
            </span>
            <span className={`flex items-center gap-1 ${recourse.within_feasible_range ? "text-console-positive" : "text-console-warning"}`}>
              {recourse.within_feasible_range ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
              {recourse.within_feasible_range ? "Within realistic range" : "Outside realistic range"}
            </span>
            <span className={`flex items-center gap-1 ${recourse.validity ? "text-console-positive" : "text-console-critical"}`}>
              {recourse.validity ? <CheckCircle2 className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
              {recourse.validity ? "Verified: flips to BENIGN" : "Not verified to flip"}
            </span>
          </div>
        </div>
      )}
    </div>
  );
}
