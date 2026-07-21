/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { Users, Brain, CheckCircle2, Play, Loader2, GitCompare, AlertTriangle } from "lucide-react";
import { api, Narrative, AgentTrace, ApiError } from "../api";
import { EfmBadge } from "./Tags";

interface AgentTracePanelProps {
  alertId: string;
}

export function AgentTracePanel({ alertId }: AgentTracePanelProps) {
  const [singleNarrative, setSingleNarrative] = useState<Narrative | null>(null);
  const [multiNarrative, setMultiNarrative] = useState<Narrative | null>(null);
  const [trace, setTrace] = useState<AgentTrace | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [compareMode, setCompareMode] = useState(false);

  const isResearcher = api.getCurrentUser()?.role === "researcher";

  const load = async () => {
    setLoading(true);
    try {
      const [single, multi] = await Promise.all([
        api.getNarrative(alertId, "analyst", "single"),
        api.getNarrative(alertId, "analyst", "multiagent"),
      ]);
      setSingleNarrative(single);
      setMultiNarrative(multi);
      setTrace(multi ? await api.getNarrativeTrace(alertId) : null);
      setError(null);
    } catch (e: any) {
      setError(e instanceof ApiError ? e.message : "Couldn't load investigation trace.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setCompareMode(false);
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alertId]);

  const handleGenerate = async () => {
    setGenerating(true);
    setError(null);
    try {
      await api.generateMultiagentNarrative(alertId);
      await load();
    } catch (e: any) {
      setError(e instanceof ApiError ? e.message : "Multi-agent generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  if (loading) {
    return <div className="h-24 bg-console-panel border border-console-border rounded-md animate-pulse" id="agent-trace-panel-loading" />;
  }

  return (
    <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-4" id="agent-trace-panel">
      <div className="flex items-center justify-between border-b border-console-border pb-2">
        <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5">
          <Users className="w-4 h-4 text-console-accent" />
          Investigation Trace (W2)
        </h3>
        {multiNarrative && (
          <button
            onClick={() => setCompareMode((v) => !v)}
            className={`flex items-center gap-1.5 px-2 py-1 rounded text-[10px] font-mono font-bold uppercase tracking-wider border transition-colors ${
              compareMode
                ? "bg-console-accent-dim text-console-accent border-console-accent/40"
                : "border-console-border text-console-muted hover:text-console-text"
            }`}
          >
            <GitCompare className="w-3.5 h-3.5" />
            Compare single vs multi-agent
          </button>
        )}
      </div>

      {error && <p className="text-xs text-console-critical font-mono">{error}</p>}

      {!multiNarrative && (
        <div className="space-y-2.5">
          <p className="text-xs text-console-muted italic">
            No multi-agent narrative has been generated for this alert yet.
          </p>
          {isResearcher ? (
            <button
              onClick={handleGenerate}
              disabled={generating}
              className="flex items-center gap-1.5 px-3 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-console-accent rounded font-mono text-xs font-bold uppercase tracking-wider disabled:opacity-50"
            >
              {generating ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5 fill-current" />}
              {generating ? "Running 3-agent pipeline — real LLM x3, can take minutes" : "Run multi-agent investigation"}
            </button>
          ) : (
            <p className="text-[10px] text-console-muted">Only researcher accounts can trigger this.</p>
          )}
        </div>
      )}

      {multiNarrative && trace && (
        <>
          {compareMode && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3" id="agent-trace-compare">
              <div className="bg-console-header-bg border border-console-border rounded-md p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-console-muted font-bold">Single-LLM</span>
                  {singleNarrative?.efm != null && <EfmBadge score={singleNarrative.efm} />}
                </div>
                <p className="text-xs text-console-text leading-relaxed">
                  {singleNarrative ? singleNarrative.text : "No single-LLM narrative for this alert yet."}
                </p>
              </div>
              <div className="bg-console-header-bg border border-console-border rounded-md p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-mono text-[10px] uppercase tracking-wider text-console-accent font-bold">Multi-agent</span>
                  {multiNarrative.efm != null && <EfmBadge score={multiNarrative.efm} />}
                </div>
                <p className="text-xs text-console-text leading-relaxed">{multiNarrative.text}</p>
              </div>
            </div>
          )}

          <div className="space-y-3" id="agent-trace-steps">
            {/* Step 1: Evidence Agent */}
            <div className="bg-console-header-bg border border-console-border rounded-md p-3 space-y-2">
              <div className="flex items-center gap-2 text-[10px] uppercase font-mono text-console-muted tracking-wider">
                <span className="w-4 h-4 rounded-full bg-console-accent-dim border border-console-accent text-console-accent flex items-center justify-center font-bold text-[9px]">1</span>
                <Users className="w-3.5 h-3.5 text-console-accent" />
                <span>Evidence Agent</span>
              </div>
              <div className="text-xs font-mono space-y-1">
                {trace.evidence_bundle.features.map((f, i) => (
                  <div key={i} className="flex justify-between text-console-text">
                    <span className="truncate">{f.feature}</span>
                    <span className="text-console-muted">{f.value}</span>
                  </div>
                ))}
                <div className="flex justify-between border-t border-console-border/60 pt-1 mt-1 text-console-muted">
                  <span>correlated_alerts</span>
                  <span>{trace.evidence_bundle.correlated_alerts}</span>
                </div>
              </div>
            </div>

            {/* Step 2: Reasoning Agent */}
            <div className="bg-console-header-bg border border-console-border rounded-md p-3 space-y-2">
              <div className="flex items-center gap-2 text-[10px] uppercase font-mono text-console-muted tracking-wider">
                <span className="w-4 h-4 rounded-full bg-console-accent-dim border border-console-accent text-console-accent flex items-center justify-center font-bold text-[9px]">2</span>
                <Brain className="w-3.5 h-3.5 text-console-accent" />
                <span>Reasoning Agent</span>
              </div>
              <p className="text-xs text-console-text leading-relaxed">{trace.reasoning.reasoning}</p>
              <div className="flex flex-wrap gap-1.5">
                {trace.reasoning.claimed_features.map((f) => (
                  <span key={f} className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-console-bg border border-console-border text-console-text">
                    {f}
                  </span>
                ))}
              </div>
            </div>

            {/* Step 3: Coordinator */}
            <div className="bg-console-header-bg border border-console-border rounded-md p-3 space-y-2">
              <div className="flex items-center gap-2 text-[10px] uppercase font-mono text-console-muted tracking-wider">
                <span className="w-4 h-4 rounded-full bg-console-accent-dim border border-console-accent text-console-accent flex items-center justify-center font-bold text-[9px]">3</span>
                <CheckCircle2 className="w-3.5 h-3.5 text-console-accent" />
                <span>Coordinator (consistency check)</span>
              </div>
              <p className="text-xs text-console-text leading-relaxed">{trace.coordinator.narrative}</p>
              {trace.coordinator.removed_unsupported.length > 0 ? (
                <div className="flex items-start gap-2 p-2 rounded bg-amber-500/10 border border-console-warning/20">
                  <AlertTriangle className="w-3.5 h-3.5 text-console-warning shrink-0 mt-0.5" />
                  <p className="text-[11px] text-console-text leading-relaxed">
                    <span className="font-semibold text-console-warning">Removed as unsupported:</span>{" "}
                    {trace.coordinator.removed_unsupported.join(", ")}
                  </p>
                </div>
              ) : (
                <p className="text-[10px] text-console-positive font-mono">Nothing removed — reasoning was fully supported by the evidence bundle.</p>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
