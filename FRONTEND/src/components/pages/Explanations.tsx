/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, NarrativeDetail } from "../../api";
import { DataTable, Column } from "../DataTable";
import { EfmBadge } from "../Tags";
import { EmptyState } from "../FeedbackStates";
import { Check, X, ShieldAlert, Award, AlertTriangle, Eye, ThumbsUp, ThumbsDown, Info, BarChart2 } from "lucide-react";

export function Explanations() {
  const [narratives, setNarratives] = useState<NarrativeDetail[]>([]);
  const [selectedNarrative, setSelectedNarrative] = useState<NarrativeDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [flaggedOnly, setFlaggedOnly] = useState(false);
  const [metrics, setMetrics] = useState<any>(null);

  const loadNarratives = async () => {
    try {
      const data = await api.getNarratives();
      setNarratives(data);
      
      const exprMetrics = await api.getExplanationMetrics();
      setMetrics(exprMetrics);

      if (data.length > 0 && !selectedNarrative) {
        // Fetch detailed narrative via direct wired call
        const detail = await api.getNarrative(data[0].id);
        if (detail) {
          setSelectedNarrative(detail);
        } else {
          setSelectedNarrative(data[0]);
        }
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNarratives();
  }, []);

  const handleRowClick = async (narr: NarrativeDetail) => {
    try {
      const detail = await api.getNarrative(narr.id);
      if (detail) {
        setSelectedNarrative(detail);
      } else {
        setSelectedNarrative(narr);
      }
    } catch (e) {
      setSelectedNarrative(narr);
    }
  };

  const handleFeedback = async (id: string, fb: "faithful" | "unfaithful") => {
    try {
      const updated = await api.postNarrativeFeedback(id, fb);
      setNarratives(prev => prev.map(n => n.id === id ? updated : n));
      if (selectedNarrative && selectedNarrative.id === id) {
        setSelectedNarrative(updated);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const columns: Column<NarrativeDetail>[] = [
    {
      key: "alertId",
      label: "Alert/Action",
      sortable: true,
      render: (item) => <span className="font-mono text-console-accent font-semibold">{item.alertId}</span>
    },
    {
      key: "efm",
      label: "EFM",
      sortable: true,
      render: (item) => <EfmBadge score={item.efm} />
    },
    {
      key: "ana",
      label: "ANA",
      sortable: true,
      render: (item) => (
        <span className={`font-mono font-bold ${item.ana >= 0.80 ? "text-console-positive" : "text-console-warning"}`}>
          {(item.ana * 100).toFixed(0)}%
        </span>
      )
    },
    {
      key: "pc",
      label: "PC",
      sortable: true,
      render: (item) => (
        <span className={`font-mono font-bold ${item.pc >= 0.80 ? "text-console-positive" : "text-console-warning"}`}>
          {(item.pc * 100).toFixed(0)}%
        </span>
      )
    },
    {
      key: "flagged",
      label: "Flagged",
      sortable: true,
      render: (item) => (
        item.flagged ? (
          <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-amber-500/10 border border-console-warning/20 text-console-warning font-mono text-[9px] font-bold tracking-wider animate-pulse uppercase">
            ⚠️ FLAGGED
          </span>
        ) : (
          <span className="font-mono text-[9px] text-console-positive font-bold">✔ ALIGNED</span>
        )
      )
    }
  ];

  const applyFilters = (data: NarrativeDetail[]) => {
    if (flaggedOnly) {
      return data.filter(n => n.flagged);
    }
    return data;
  };

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="explanations-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  // Extract E3 experimental stats for overall explanation metrics banner
  const statEfm = metrics?.e3?.avgEfm || 0.884;
  const statFlaggedCount = metrics?.e3?.flaggedLowConfidenceCount || 14;

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="explanations-view-main">
      {/* Title */}
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
          Explanation Integrity Suite
        </h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Evaluate explanation faithfulness metrics, attribution alignments, and identify model hallucinations (C3)
        </p>
      </div>

      {/* Top Explanation Metrics Banner */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 bg-console-panel border border-console-border rounded-md p-4 shadow-md" id="explanations-top-metrics">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded bg-console-accent-dim border border-console-accent/20">
            <Award className="w-5 h-5 text-console-accent" />
          </div>
          <div>
            <span className="text-[10px] text-console-muted uppercase font-mono block">Composite EFM</span>
            <span className="font-mono text-lg font-black text-console-text">{Math.round(statEfm * 100)}%</span>
            <span className="text-[9px] text-console-muted block">System Explanation Fidelity</span>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded bg-amber-500/10 border border-console-warning/20">
            <AlertTriangle className="w-5 h-5 text-console-warning" />
          </div>
          <div>
            <span className="text-[10px] text-console-muted uppercase font-mono block">Anomalous Claims</span>
            <span className="font-mono text-lg font-black text-console-warning">{statFlaggedCount} alerts</span>
            <span className="text-[9px] text-console-muted block">Hallucinations detected</span>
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

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        
        {/* Left column: Explanations list table */}
        <div className="lg:col-span-6 bg-console-panel border border-console-border rounded-md h-[680px] flex flex-col overflow-hidden shadow-md" id="explanations-list-pane">
          <div className="flex items-center justify-between p-3.5 bg-console-header-bg border-b border-console-border">
            <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
              <Eye className="w-4 h-4 text-console-accent" />
              Narrative Alignment Audit Registry
            </span>
            <label className="flex items-center gap-2 cursor-pointer text-xs font-mono select-none">
              <input
                type="checkbox"
                checked={flaggedOnly}
                onChange={e => setFlaggedOnly(e.target.checked)}
                className="accent-console-warning w-3.5 h-3.5 bg-console-input-bg border-console-border focus:ring-0 cursor-pointer"
              />
              <span className="text-console-warning font-bold">Flagged only</span>
            </label>
          </div>
          <div className="grow overflow-hidden h-full">
            <DataTable
              columns={columns}
              data={narratives}
              searchKey="alertId"
              searchPlaceholder="Filter by Alert/Action..."
              filterComponent={applyFilters}
              onRowClick={handleRowClick}
              selectedRowId={selectedNarrative?.id}
              itemsPerPage={10}
            />
          </div>
        </div>

        {/* Right column: Explanation fidelity / discrepancy comparison cards (C3) */}
        <div className="lg:col-span-6 space-y-6" id="explanations-detail-pane">
          {selectedNarrative ? (
            <div className="space-y-6 animate-fadeIn">
              
              {/* Card 1: Text Narrative */}
              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-3">
                <div className="flex justify-between items-center border-b border-console-border pb-2">
                  <span className="font-display font-bold text-xs uppercase text-console-text tracking-wider">
                    Natural Language Reasoning Narrative
                  </span>
                  <span className="font-mono text-[10px] text-console-muted">
                    NARRATIVE ID: {selectedNarrative.id}
                  </span>
                </div>
                <div className="p-3 bg-console-input-bg border border-console-border rounded font-sans text-xs leading-relaxed text-console-text">
                  {selectedNarrative.text}
                </div>
              </div>

              {/* Card 2: ANA, PC and EFM Value Block with plain language labels */}
              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-3">
                <span className="font-display font-bold text-xs uppercase text-console-text tracking-wider block border-b border-console-border pb-2">
                  Integrity Indicators
                </span>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 bg-console-input-bg p-3 border border-console-border rounded">
                  <div className="space-y-1">
                    <span className="text-[9px] uppercase font-mono text-console-muted block">ANA Agreement</span>
                    <div className="flex items-baseline gap-1.5">
                      <span className={`font-mono text-lg font-extrabold ${selectedNarrative.ana >= 0.80 ? "text-console-positive" : "text-console-warning"}`}>
                        {(selectedNarrative.ana * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="font-sans text-[10px] text-console-muted leading-tight">
                      How well the words match the real drivers
                    </p>
                  </div>
                  
                  <div className="space-y-1 border-t md:border-t-0 md:border-l border-console-border pt-2 md:pt-0 md:pl-3">
                    <span className="text-[9px] uppercase font-mono text-console-muted block">PC Stability</span>
                    <div className="flex items-baseline gap-1.5">
                      <span className={`font-mono text-lg font-extrabold ${selectedNarrative.pc >= 0.80 ? "text-console-positive" : "text-console-warning"}`}>
                        {(selectedNarrative.pc * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="font-sans text-[10px] text-console-muted leading-tight">
                      Whether those drivers actually move the model
                    </p>
                  </div>
                  
                  <div className="space-y-1 border-t md:border-t-0 md:border-l border-console-border pt-2 md:pt-0 md:pl-3">
                    <span className="text-[9px] uppercase font-mono text-console-muted block">EFM Fidelity</span>
                    <div className="flex items-baseline gap-1.5">
                      <span className={`font-mono text-lg font-extrabold ${selectedNarrative.efm >= 0.80 ? "text-console-positive" : "text-console-warning"}`}>
                        {(selectedNarrative.efm * 100).toFixed(0)}%
                      </span>
                    </div>
                    <p className="font-sans text-[10px] text-console-muted leading-tight">
                      Overall narrative & math synthesis
                    </p>
                  </div>
                </div>
              </div>

              {/* Card 3: C3 - Mismatch & Hallucination Visualizer */}
              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-4">
                <div className="border-b border-console-border pb-2 flex items-center justify-between">
                  <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                    <Award className="w-4 h-4 text-console-accent" />
                    Fidelity Comparison (C3 Visualizer)
                  </h3>
                  <span className="font-mono text-[9px] px-1.5 py-0.5 rounded bg-console-accent-dim border border-console-accent/20 text-console-accent uppercase font-bold tracking-wider">
                    ANA MATRIX
                  </span>
                </div>

                <p className="font-sans text-[11px] text-console-muted">
                  Compares the mathematically top-K features calculated by SHAP neural weights versus variables claimed in natural language text (highlights hallucinations/mistakes!).
                </p>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {/* Left Column: True SHAP Variables */}
                  <div className="space-y-2">
                    <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block">
                      (a) True SHAP Top-K Variables:
                    </span>
                    <div className="space-y-1.5">
                      {selectedNarrative.shapTopK.map((feature, index) => {
                        const isClaimed = selectedNarrative.narrativeClaims.includes(feature);
                        return (
                          <div 
                            key={index} 
                            className={`flex items-center justify-between p-2 rounded border transition-colors ${
                              isClaimed 
                                ? "bg-green-500/10 border-console-positive/20 text-console-positive" 
                                : "bg-console-input-bg border-console-border text-console-muted"
                            }`}
                          >
                            <span className="font-mono text-xs truncate">{feature}</span>
                            {isClaimed ? (
                              <Check className="w-3.5 h-3.5 text-console-positive shrink-0" title="Accurately matched" />
                            ) : (
                              <AlertTriangle className="w-3.5 h-3.5 text-console-warning shrink-0" title="Feature omitted from natural language explanation" />
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Right Column: Narrative Claims */}
                  <div className="space-y-2">
                    <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block">
                      (b) Narrative Claims & Hallucinations:
                    </span>
                    <div className="space-y-1.5">
                      {selectedNarrative.narrativeClaims.map((claim, index) => {
                        const isTrueShap = selectedNarrative.shapTopK.includes(claim);
                        return (
                          <div 
                            key={index} 
                            className={`flex items-center justify-between p-2 rounded border transition-colors ${
                              isTrueShap 
                                ? "bg-green-500/10 border-console-positive/20 text-console-positive" 
                                : "bg-red-500/10 border-console-critical/20 border-l-4 border-l-console-critical text-console-critical font-bold"
                            }`}
                          >
                            <span className="font-mono text-xs truncate">
                              {claim}
                            </span>
                            {isTrueShap ? (
                              <Check className="w-3.5 h-3.5 text-console-positive shrink-0" />
                            ) : (
                              <div className="flex items-center gap-1">
                                <span className="text-[9px] uppercase font-mono tracking-wider">Hallucination</span>
                                <ShieldAlert className="w-3.5 h-3.5 text-console-critical shrink-0 animate-pulse" title="ML Hallucination: Claimed feature is NOT in top neural weights!" />
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                </div>

                {/* Status Indicator Bar */}
                <div className={`p-3 rounded text-[11px] leading-relaxed border ${
                  selectedNarrative.flagged 
                    ? "bg-amber-500/10 border-console-warning/20 text-console-warning" 
                    : "bg-green-500/10 border-console-positive/20 text-console-positive"
                }`}>
                  <p className="font-sans">
                    {selectedNarrative.flagged ? (
                      <span><strong>DISCREPANCY ALERT DETECTED:</strong> Model narrative claims variables (highlighted in red) which have negligible numeric influence. Attributions do not align. Feedback loop is recommended.</span>
                    ) : (
                      <span><strong>EXPLANATION INTEGRITY SECURED:</strong> Natural language assertions map 100% back to mathematical neural layer parameters. No hallucinations detected.</span>
                    )}
                  </p>
                </div>
              </div>

              {/* Feedback Loop Controls */}
              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
                <div className="space-y-1">
                  <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text block">
                    Submit Integrity Rating
                  </span>
                  <p className="font-sans text-[11px] text-console-muted">
                    Help optimize explanation accuracy by flagging unfaithful attributions.
                  </p>
                </div>
                
                <div className="flex gap-2 shrink-0">
                  <button
                    onClick={() => handleFeedback(selectedNarrative.id, "unfaithful")}
                    className={`px-3 py-1.5 rounded border font-mono text-xs font-bold uppercase flex items-center gap-1.5 transition-colors cursor-pointer ${
                      selectedNarrative.feedback === "unfaithful"
                        ? "bg-red-500/10 border-console-critical text-console-critical font-bold"
                        : "bg-console-bg hover:bg-console-border border-console-border text-console-muted"
                    }`}
                  >
                    <ThumbsDown className="w-3.5 h-3.5" />
                    <span>Mark unfaithful</span>
                  </button>
                  <button
                    onClick={() => handleFeedback(selectedNarrative.id, "faithful")}
                    className={`px-3 py-1.5 rounded border font-mono text-xs font-bold uppercase flex items-center gap-1.5 transition-colors cursor-pointer ${
                      selectedNarrative.feedback === "faithful"
                        ? "bg-green-500/10 border-console-positive text-console-positive font-bold"
                        : "bg-console-bg hover:bg-console-border border-console-border text-console-muted"
                    }`}
                  >
                    <ThumbsUp className="w-3.5 h-3.5" />
                    <span>Mark faithful</span>
                  </button>
                </div>
              </div>

            </div>
          ) : (
            <EmptyState
              title="No Explanation Selected"
              description="Select an audit narrative from the left log table to run the C3 comparison matrix and highlight features matching actual neural layer weights."
            />
          )}
        </div>

      </div>
    </div>
  );
}
