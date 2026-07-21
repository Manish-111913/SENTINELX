/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Narrative, E3Metrics } from "../../api";
import { DataTable, Column } from "../DataTable";
import { EfmBadge } from "../Tags";
import { EmptyState, ErrorState } from "../FeedbackStates";
import { StudyConsole } from "../StudyConsole";
import { Check, ShieldAlert, Award, AlertTriangle, Eye, ThumbsUp, ThumbsDown, BarChart2, FlaskConical } from "lucide-react";

export function Explanations() {
  const isResearcher = api.getCurrentUser()?.role === "researcher";
  const [activeTab, setActiveTab] = useState<"explorer" | "study">("explorer");
  const [narratives, setNarratives] = useState<Narrative[]>([]);
  const [selectedNarrative, setSelectedNarrative] = useState<Narrative | null>(null);
  const [trueTopK, setTrueTopK] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [metrics, setMetrics] = useState<E3Metrics | null>(null);
  const [feedbackSent, setFeedbackSent] = useState<"faithful" | "unfaithful" | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const [narrativesPage, e3] = await Promise.all([api.getNarratives({ limit: 200 }), api.getE3Metrics()]);
      setNarratives(narrativesPage.items);
      setMetrics(e3);
      setError(null);
      if (narrativesPage.items.length > 0 && !selectedNarrative) {
        setSelectedNarrative(narrativesPage.items[0]);
      }
    } catch (e: any) {
      setError(e.message || "Couldn't load explanations.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // The true SHAP top-k for the selected narrative's alert (for the C3 comparison view).
  useEffect(() => {
    if (!selectedNarrative) {
      setTrueTopK([]);
      return;
    }
    setFeedbackSent(null);
    let cancelled = false;
    api
      .getExplanation(selectedNarrative.alert_id, "shap")
      .then((attribution) => {
        if (!cancelled) setTrueTopK(attribution.top_features.map((f) => f.feature));
      })
      .catch(() => {
        if (!cancelled) setTrueTopK([]);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedNarrative]);

  const handleFeedback = async (verdict: "faithful" | "unfaithful") => {
    if (!selectedNarrative) return;
    try {
      await api.submitNarrativeFeedback(selectedNarrative.id, verdict);
      setFeedbackSent(verdict);
    } catch (e) {
      console.error(e);
    }
  };

  const columns: Column<Narrative>[] = [
    {
      key: "alert_id",
      label: "Alert",
      sortable: true,
      render: (item) => <span className="font-mono text-console-accent font-semibold">{item.alert_id.slice(0, 8)}</span>,
    },
    {
      key: "efm",
      label: "EFM",
      sortable: true,
      render: (item) => (item.efm !== null ? <EfmBadge score={item.efm} /> : <span className="text-console-muted text-xs">—</span>),
    },
    {
      key: "efm_ana",
      label: "ANA",
      sortable: true,
      render: (item) =>
        item.efm_ana !== null ? (
          <span className={`font-mono font-bold ${item.efm_ana >= 0.8 ? "text-console-positive" : "text-console-warning"}`}>{(item.efm_ana * 100).toFixed(0)}%</span>
        ) : (
          <span className="text-console-muted text-xs">—</span>
        ),
    },
    {
      key: "efm_pc",
      label: "PC",
      sortable: true,
      render: (item) =>
        item.efm_pc !== null ? (
          <span className={`font-mono font-bold ${item.efm_pc >= 0.8 ? "text-console-positive" : "text-console-warning"}`}>{(item.efm_pc * 100).toFixed(0)}%</span>
        ) : (
          <span className="text-console-muted text-xs">—</span>
        ),
    },
    {
      key: "flagged",
      label: "Flagged",
      sortable: true,
      render: (item) =>
        item.flagged ? (
          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/10 border border-console-warning/20 text-console-warning font-mono text-[9px] font-bold tracking-wider animate-pulse uppercase">
            ⚠️ FLAGGED
          </span>
        ) : (
          <span className="font-mono text-[9px] text-console-positive font-bold">✔ ALIGNED</span>
        ),
    },
  ];

  const applyFilters = (data: Narrative[]) => (flaggedOnly ? data.filter((n) => n.flagged) : data);

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="explanations-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load explanations" message={error} onRetry={load} />
      </div>
    );
  }

  const statEfm = metrics?.avg_efm ?? null;
  const statFlaggedCount = metrics && metrics.flagged_rate !== null ? Math.round(metrics.flagged_rate * metrics.count) : 0;

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="explanations-view-main">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">Explanation Integrity Suite</h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Evaluate explanation faithfulness metrics, attribution alignments, and identify model hallucinations (C3)
        </p>
      </div>

      {isResearcher && (
        <div className="flex border-b border-console-border gap-2" id="explanations-tabs">
          <button
            onClick={() => setActiveTab("explorer")}
            className={`px-4 py-2 font-display text-xs font-bold uppercase tracking-wider border-b-2 -mb-[2px] transition-all flex items-center gap-1.5 ${
              activeTab === "explorer" ? "border-console-accent text-console-text" : "border-transparent text-console-muted hover:text-console-text"
            }`}
          >
            <Eye className="w-4 h-4" />
            Explorer
          </button>
          <button
            onClick={() => setActiveTab("study")}
            className={`px-4 py-2 font-display text-xs font-bold uppercase tracking-wider border-b-2 -mb-[2px] transition-all flex items-center gap-1.5 ${
              activeTab === "study" ? "border-console-accent text-console-text" : "border-transparent text-console-muted hover:text-console-text"
            }`}
          >
            <FlaskConical className="w-4 h-4" />
            Faithfulness Study
          </button>
        </div>
      )}

      {activeTab === "study" && isResearcher ? (
        <StudyConsole />
      ) : (
      <>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 bg-console-panel border border-console-border rounded-md p-4 shadow-md" id="explanations-top-metrics">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded bg-console-accent-dim border border-console-accent/20">
            <Award className="w-5 h-5 text-console-accent" />
          </div>
          <div>
            <span className="text-[10px] text-console-muted uppercase font-mono block">Composite EFM</span>
            <span className="font-mono text-lg font-black text-console-text">{statEfm !== null ? `${Math.round(statEfm * 100)}%` : "—"}</span>
            <span className="text-[9px] text-console-muted block">System Explanation Fidelity (E3, n={metrics?.count ?? 0})</span>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded bg-amber-500/10 border border-console-warning/20">
            <AlertTriangle className="w-5 h-5 text-console-warning" />
          </div>
          <div>
            <span className="text-[10px] text-console-muted uppercase font-mono block">Flagged Narratives</span>
            <span className="font-mono text-lg font-black text-console-warning">{statFlaggedCount}</span>
            <span className="text-[9px] text-console-muted block">Below EFM threshold or hallucinated</span>
          </div>
        </div>

        <div className="flex items-center gap-3 col-span-1 md:col-span-2">
          <div className="p-2.5 rounded bg-green-500/10 border border-console-positive/20">
            <BarChart2 className="w-5 h-5 text-console-positive" />
          </div>
          <div>
            <span className="text-[10px] text-console-muted uppercase font-mono block">Research Objective</span>
            <p className="text-[11px] text-console-text leading-snug">
              Compare human-readable explanation reasoning directly with underlying model parameters to secure absolute transparency.
            </p>
          </div>
        </div>
      </div>

      {narratives.length === 0 ? (
        <EmptyState title="No Narratives Yet" description="Narratives are generated automatically after an alert is detected. Start a replay from Experiments to see them." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-6 bg-console-panel border border-console-border rounded-md h-[680px] flex flex-col overflow-hidden shadow-md" id="explanations-list-pane">
            <div className="flex items-center justify-between p-3.5 bg-console-header-bg border-b border-console-border">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Eye className="w-4 h-4 text-console-accent" />
                Narrative Alignment Audit Registry
              </span>
              <label className="flex items-center gap-2 cursor-pointer text-xs font-mono select-none">
                <input type="checkbox" checked={flaggedOnly} onChange={(e) => setFlaggedOnly(e.target.checked)} className="accent-console-warning w-3.5 h-3.5 bg-console-input-bg border-console-border focus:ring-0 cursor-pointer" />
                <span className="text-console-warning font-bold">Flagged only</span>
              </label>
            </div>
            <div className="grow overflow-hidden h-full">
              <DataTable
                columns={columns}
                data={narratives}
                searchKey="alert_id"
                searchPlaceholder="Filter by Alert ID..."
                filterComponent={applyFilters}
                onRowClick={setSelectedNarrative}
                selectedRowId={selectedNarrative?.id}
                itemsPerPage={10}
              />
            </div>
          </div>

          <div className="lg:col-span-6 space-y-6" id="explanations-detail-pane">
            {selectedNarrative ? (
              <div className="space-y-6 animate-fadeIn">
                <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-3">
                  <div className="flex justify-between items-center border-b border-console-border pb-2">
                    <span className="font-display font-bold text-xs uppercase text-console-text tracking-wider">Natural Language Reasoning Narrative</span>
                    <span className="font-mono text-[10px] text-console-muted">
                      {selectedNarrative.llm_provider}/{selectedNarrative.model_name}
                    </span>
                  </div>
                  <div className="p-3 bg-console-input-bg border border-console-border rounded font-sans text-xs leading-relaxed text-console-text">{selectedNarrative.text}</div>
                </div>

                <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-3">
                  <span className="font-display font-bold text-xs uppercase text-console-text tracking-wider block border-b border-console-border pb-2">Integrity Indicators</span>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3 bg-console-input-bg p-3 border border-console-border rounded">
                    <div className="space-y-1">
                      <span className="text-[9px] uppercase font-mono text-console-muted block">ANA Agreement</span>
                      <span className={`font-mono text-lg font-extrabold ${(selectedNarrative.efm_ana ?? 0) >= 0.8 ? "text-console-positive" : "text-console-warning"}`}>
                        {selectedNarrative.efm_ana !== null ? `${(selectedNarrative.efm_ana * 100).toFixed(0)}%` : "—"}
                      </span>
                      <p className="font-sans text-[10px] text-console-muted leading-tight">How well the words match the real drivers</p>
                    </div>
                    <div className="space-y-1 border-t md:border-t-0 md:border-l border-console-border pt-2 md:pt-0 md:pl-3">
                      <span className="text-[9px] uppercase font-mono text-console-muted block">PC Stability</span>
                      <span className={`font-mono text-lg font-extrabold ${(selectedNarrative.efm_pc ?? 0) >= 0.8 ? "text-console-positive" : "text-console-warning"}`}>
                        {selectedNarrative.efm_pc !== null ? `${(selectedNarrative.efm_pc * 100).toFixed(0)}%` : "—"}
                      </span>
                      <p className="font-sans text-[10px] text-console-muted leading-tight">Whether those drivers actually move the model</p>
                    </div>
                    <div className="space-y-1 border-t md:border-t-0 md:border-l border-console-border pt-2 md:pt-0 md:pl-3">
                      <span className="text-[9px] uppercase font-mono text-console-muted block">EFM Fidelity</span>
                      <span className={`font-mono text-lg font-extrabold ${(selectedNarrative.efm ?? 0) >= 0.6 ? "text-console-positive" : "text-console-warning"}`}>
                        {selectedNarrative.efm !== null ? `${(selectedNarrative.efm * 100).toFixed(0)}%` : "—"}
                      </span>
                      <p className="font-sans text-[10px] text-console-muted leading-tight">Overall narrative &amp; math synthesis</p>
                    </div>
                  </div>
                </div>

                <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-4">
                  <div className="border-b border-console-border pb-2 flex items-center justify-between">
                    <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                      <Award className="w-4 h-4 text-console-accent" />
                      Fidelity Comparison (C3 Visualizer)
                    </h3>
                  </div>
                  <p className="font-sans text-[11px] text-console-muted">
                    Compares the real SHAP top-K features against features claimed in the narrative — highlights hallucinations.
                  </p>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="space-y-2">
                      <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block">(a) True SHAP Top-K Variables:</span>
                      <div className="space-y-1.5">
                        {trueTopK.map((feature, index) => {
                          const isClaimed = selectedNarrative.claimed_features_json.includes(feature);
                          return (
                            <div key={index} className={`flex items-center justify-between p-2 rounded border transition-colors ${isClaimed ? "bg-green-500/10 border-console-positive/20 text-console-positive" : "bg-console-input-bg border-console-border text-console-muted"}`}>
                              <span className="font-mono text-xs truncate">{feature}</span>
                              {isClaimed ? <Check className="w-3.5 h-3.5 text-console-positive shrink-0" /> : <AlertTriangle className="w-3.5 h-3.5 text-console-warning shrink-0" title="Omitted from narrative" />}
                            </div>
                          );
                        })}
                        {trueTopK.length === 0 && <p className="text-[11px] text-console-muted italic">No attribution available.</p>}
                      </div>
                    </div>

                    <div className="space-y-2">
                      <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block">(b) Narrative Claims &amp; Hallucinations:</span>
                      <div className="space-y-1.5">
                        {selectedNarrative.claimed_features_json.map((claim, index) => {
                          const isTrueShap = trueTopK.includes(claim);
                          return (
                            <div key={index} className={`flex items-center justify-between p-2 rounded border transition-colors ${isTrueShap ? "bg-green-500/10 border-console-positive/20 text-console-positive" : "bg-red-500/10 border-console-critical/20 border-l-4 border-l-console-critical text-console-critical font-bold"}`}>
                              <span className="font-mono text-xs truncate">{claim}</span>
                              {isTrueShap ? (
                                <Check className="w-3.5 h-3.5 text-console-positive shrink-0" />
                              ) : (
                                <div className="flex items-center gap-1">
                                  <span className="text-[9px] uppercase font-mono tracking-wider">Hallucination</span>
                                  <ShieldAlert className="w-3.5 h-3.5 text-console-critical shrink-0 animate-pulse" />
                                </div>
                              )}
                            </div>
                          );
                        })}
                        {selectedNarrative.claimed_features_json.length === 0 && <p className="text-[11px] text-console-muted italic">Narrative claimed no specific features.</p>}
                      </div>
                    </div>
                  </div>

                  <div className={`p-3 rounded text-[11px] leading-relaxed border ${selectedNarrative.flagged ? "bg-amber-500/10 border-console-warning/20 text-console-warning" : "bg-green-500/10 border-console-positive/20 text-console-positive"}`}>
                    <p className="font-sans">
                      {selectedNarrative.flagged ? (
                        <span>
                          <strong>DISCREPANCY ALERT:</strong> narrative claims variables with negligible numeric influence, or a fallback template was used. Review before trusting.
                        </span>
                      ) : (
                        <span>
                          <strong>EXPLANATION INTEGRITY SECURED:</strong> narrative claims align with real attribution. No hallucinations detected.
                        </span>
                      )}
                    </p>
                  </div>
                </div>

                <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                  <div className="space-y-1">
                    <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text block">Submit Integrity Rating</span>
                    <p className="font-sans text-[11px] text-console-muted">Help optimize explanation accuracy by flagging unfaithful attributions.</p>
                  </div>

                  <div className="flex gap-2 shrink-0">
                    <button
                      onClick={() => handleFeedback("unfaithful")}
                      disabled={feedbackSent !== null}
                      className={`px-3 py-1.5 rounded border font-mono text-xs font-bold uppercase flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-40 ${
                        feedbackSent === "unfaithful" ? "bg-red-500/10 border-console-critical text-console-critical font-bold" : "bg-console-bg hover:bg-console-border border-console-border text-console-muted"
                      }`}
                    >
                      <ThumbsDown className="w-3.5 h-3.5" />
                      <span>Mark unfaithful</span>
                    </button>
                    <button
                      onClick={() => handleFeedback("faithful")}
                      disabled={feedbackSent !== null}
                      className={`px-3 py-1.5 rounded border font-mono text-xs font-bold uppercase flex items-center gap-1.5 transition-colors cursor-pointer disabled:opacity-40 ${
                        feedbackSent === "faithful" ? "bg-green-500/10 border-console-positive text-console-positive font-bold" : "bg-console-bg hover:bg-console-border border-console-border text-console-muted"
                      }`}
                    >
                      <ThumbsUp className="w-3.5 h-3.5" />
                      <span>Mark faithful</span>
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <EmptyState title="No Explanation Selected" description="Select an audit narrative from the left log table to run the C3 comparison matrix." />
            )}
          </div>
        </div>
      )}
      </>
      )}
    </div>
  );
}
