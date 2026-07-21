/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import {
  FlaskConical,
  Download,
  Play,
  Loader2,
  Users,
  Sigma,
  Grid3x3,
  BarChart3,
} from "lucide-react";
import { api, StudyResult, StudyCorrelationPoint, ApiError } from "../api";
import { EmptyState, ErrorState } from "./FeedbackStates";

// --- Scatter: human faithfulness rating vs EFM ------------------------------

function CorrelationScatter({ points }: { points: StudyCorrelationPoint[] }) {
  const [hovered, setHovered] = useState<StudyCorrelationPoint | null>(null);
  const width = 420;
  const height = 260;
  const pad = { left: 36, right: 12, top: 12, bottom: 30 };
  const plotW = width - pad.left - pad.right;
  const plotH = height - pad.top - pad.bottom;

  const xScale = (rating: number) => pad.left + ((rating - 1) / 4) * plotW;
  const yScale = (efm: number) => pad.top + (1 - efm) * plotH;

  if (points.length === 0) {
    return (
      <EmptyState
        title="No human responses yet"
        description="Export the survey pack and collect at least a few ratings — the scatter renders real points only, never simulated ones."
      />
    );
  }

  return (
    <div className="relative">
      <svg width={width} height={height} role="img" aria-label="Human faithfulness rating vs EFM scatter plot">
        {/* gridlines (recessive) */}
        {[0, 0.25, 0.5, 0.75, 1].map((v) => (
          <line key={v} x1={pad.left} x2={width - pad.right} y1={yScale(v)} y2={yScale(v)} stroke="#253346" strokeWidth={1} />
        ))}
        {[1, 2, 3, 4, 5].map((v) => (
          <line key={v} x1={xScale(v)} x2={xScale(v)} y1={pad.top} y2={height - pad.bottom} stroke="#253346" strokeWidth={1} />
        ))}
        {/* axes labels */}
        {[0, 0.25, 0.5, 0.75, 1].map((v) => (
          <text key={v} x={pad.left - 6} y={yScale(v) + 3} textAnchor="end" fontSize="9" fill="#7D8CA0" fontFamily="monospace">
            {v.toFixed(2)}
          </text>
        ))}
        {[1, 2, 3, 4, 5].map((v) => (
          <text key={v} x={xScale(v)} y={height - pad.bottom + 14} textAnchor="middle" fontSize="9" fill="#7D8CA0" fontFamily="monospace">
            {v}
          </text>
        ))}
        <text x={pad.left + plotW / 2} y={height - 4} textAnchor="middle" fontSize="9" fill="#7D8CA0" fontFamily="monospace">
          MEAN FAITHFULNESS RATING (1-5)
        </text>
        <text x={12} y={pad.top + plotH / 2} textAnchor="middle" fontSize="9" fill="#7D8CA0" fontFamily="monospace" transform={`rotate(-90 12 ${pad.top + plotH / 2})`}>
          EFM
        </text>

        {/* points */}
        {points.map((p) => (
          <circle
            key={p.stimulus_id}
            cx={xScale(p.mean_faithfulness_rating)}
            cy={yScale(p.efm)}
            r={hovered?.stimulus_id === p.stimulus_id ? 6 : 4.5}
            fill={p.planted_low_faithfulness ? "#F85149" : "#3FB950"}
            fillOpacity={0.85}
            stroke="#0F1620"
            strokeWidth={1}
            onMouseEnter={() => setHovered(p)}
            onMouseLeave={() => setHovered(null)}
            style={{ cursor: "pointer" }}
          />
        ))}
      </svg>

      {hovered && (
        <div className="absolute top-1 right-1 bg-console-header-bg border border-console-border rounded px-2 py-1.5 text-[10px] font-mono shadow-lg">
          <div className="text-console-text font-bold">{hovered.stimulus_id.slice(0, 8)}…</div>
          <div className="text-console-muted">EFM: {hovered.efm.toFixed(2)}</div>
          <div className="text-console-muted">Rating: {hovered.mean_faithfulness_rating.toFixed(1)} (n={hovered.n_responses})</div>
        </div>
      )}

      <div className="flex items-center gap-4 mt-2 text-[10px] font-mono">
        <span className="flex items-center gap-1.5 text-console-muted">
          <span className="w-2.5 h-2.5 rounded-full bg-console-positive inline-block" /> Real narrative
        </span>
        <span className="flex items-center gap-1.5 text-console-muted">
          <span className="w-2.5 h-2.5 rounded-full bg-console-critical inline-block" /> Planted (W1-attacked)
        </span>
      </div>
    </div>
  );
}

// --- Sensitivity heatmap: rows = alpha/lam/k, cols = swept settings ---------

function SensitivityHeatmap({ sensitivity }: { sensitivity: StudyResult["sensitivity"] }) {
  const rows: { label: string; values: number[]; tau: number[] }[] = [
    { label: "alpha (ANA vs PC weight)", values: sensitivity.alpha.values, tau: sensitivity.alpha.tau },
    { label: "lambda (hallucination penalty)", values: sensitivity.lam.values, tau: sensitivity.lam.tau },
    { label: "k (top-features depth)", values: sensitivity.k.values, tau: sensitivity.k.tau },
  ];
  const [hovered, setHovered] = useState<{ row: string; value: number; tau: number } | null>(null);

  const cellColor = (tau: number) => {
    // Sequential single-hue (accent) ramp, light -> dark as tau -> 1.
    const clamped = Math.max(0, Math.min(1, tau));
    const lightness = 85 - clamped * 55; // 85% (low stability) -> 30% (high stability)
    return `hsl(217, 70%, ${lightness}%)`;
  };

  return (
    <div className="space-y-2">
      <div className="space-y-1.5">
        {rows.map((row) => (
          <div key={row.label} className="flex items-center gap-2">
            <span className="w-40 shrink-0 text-[9px] font-mono text-console-muted uppercase tracking-wide truncate">{row.label}</span>
            <div className="flex gap-1">
              {row.values.map((v, i) => (
                <div
                  key={i}
                  className="w-11 h-7 rounded flex items-center justify-center text-[9px] font-mono font-bold text-white cursor-pointer border border-console-border/40"
                  style={{ backgroundColor: cellColor(row.tau[i]) }}
                  onMouseEnter={() => setHovered({ row: row.label, value: v, tau: row.tau[i] })}
                  onMouseLeave={() => setHovered(null)}
                  title={`${row.label} = ${v} -> tau = ${row.tau[i].toFixed(2)}`}
                >
                  {row.tau[i].toFixed(2)}
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
      <div className="flex items-center justify-between text-[9px] font-mono text-console-muted">
        <span>{hovered ? `${hovered.row.split(" ")[0]} = ${hovered.value} -> tau = ${hovered.tau.toFixed(2)}` : "Hover a cell for its exact setting"}</span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-3 rounded" style={{ backgroundColor: cellColor(0.2) }} /> unstable
          <span className="w-3 h-3 rounded" style={{ backgroundColor: cellColor(0.9) }} /> stable
        </span>
      </div>
    </div>
  );
}

// --- Ablation AUC bars -------------------------------------------------

function AblationBars({ ablation }: { ablation: StudyResult["ablation_auc"] }) {
  const bars = [
    { key: "ana_only", label: "ANA only", value: ablation.ana_only, color: "#7D8CA0" },
    { key: "pc_only", label: "PC only", value: ablation.pc_only, color: "#4C8DFF" },
    { key: "efm", label: "Full EFM", value: ablation.efm, color: "#3FB950" },
  ];

  if (bars.every((b) => b.value === null)) {
    return <p className="text-xs text-console-muted italic">No label variance yet — build stimuli with a mix of real and planted narratives.</p>;
  }

  return (
    <div className="space-y-2">
      {bars.map((b) => (
        <div key={b.key} className="flex items-center gap-2">
          <span className="w-16 shrink-0 text-[10px] font-mono text-console-muted uppercase">{b.label}</span>
          <div className="flex-1 h-4 bg-console-bg border border-console-border rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all"
              style={{ width: `${Math.max(0, Math.min(100, ((b.value ?? 0.5) - 0.5) * 200))}%`, backgroundColor: b.color }}
            />
          </div>
          <span className="w-10 text-right text-[10px] font-mono font-bold text-console-text">{b.value !== null ? b.value.toFixed(2) : "—"}</span>
        </div>
      ))}
    </div>
  );
}

// --- Main tab ---------------------------------------------------------

export function StudyConsole() {
  const [n, setN] = useState(6);
  const [plantedFraction, setPlantedFraction] = useState(0.5);
  const [building, setBuilding] = useState(false);
  const [buildError, setBuildError] = useState<string | null>(null);

  const [results, setResults] = useState<StudyResult | null>(null);
  const [loadingResults, setLoadingResults] = useState(true);
  const [resultsError, setResultsError] = useState<string | null>(null);

  const loadResults = async () => {
    setLoadingResults(true);
    setResultsError(null);
    try {
      setResults(await api.getStudyResults());
    } catch (e: any) {
      if (e instanceof ApiError && e.status === 404) {
        setResults(null);
      } else {
        setResultsError(e instanceof ApiError ? e.message : "Couldn't load study results.");
      }
    } finally {
      setLoadingResults(false);
    }
  };

  useEffect(() => {
    loadResults();
  }, []);

  const handleBuild = async () => {
    setBuilding(true);
    setBuildError(null);
    try {
      await api.buildStimuli(n, plantedFraction);
      await loadResults();
    } catch (e: any) {
      setBuildError(e instanceof ApiError ? e.message : "Couldn't build stimuli.");
    } finally {
      setBuilding(false);
    }
  };

  return (
    <div className="space-y-6" id="faithfulness-study-tab">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Controls */}
        <div className="lg:col-span-4 bg-console-panel border border-console-border rounded-md p-5 shadow-md space-y-4" id="study-controls-card">
          <div className="border-b border-console-border pb-2">
            <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5">
              <FlaskConical className="w-4 h-4 text-console-accent" />
              Build Stimulus Set
            </h3>
          </div>

          <div className="space-y-1">
            <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Sample size</label>
            <input
              type="number"
              min={2}
              max={30}
              value={n}
              onChange={(e) => setN(Number(e.target.value))}
              disabled={building}
              className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent disabled:opacity-50"
            />
          </div>

          <div className="space-y-1">
            <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
              Planted (low-faithfulness) fraction
            </label>
            <input
              type="number"
              min={0}
              max={1}
              step={0.1}
              value={plantedFraction}
              onChange={(e) => setPlantedFraction(Number(e.target.value))}
              disabled={building}
              className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent disabled:opacity-50"
            />
            <p className="text-[10px] text-console-muted">
              Planted stimuli reuse the real W1 scaffolding attack for a genuinely misleading narrative — real LLM calls, can take a while.
            </p>
          </div>

          {building ? (
            <div className="p-3 bg-console-header-bg border border-console-border rounded-md flex items-center gap-2 text-xs font-mono text-console-accent font-bold">
              <Loader2 className="w-4 h-4 animate-spin" />
              Building stimuli — real narrative generation for planted items, can take minutes
            </div>
          ) : (
            <button
              onClick={handleBuild}
              className="w-full py-2 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-console-accent rounded font-mono text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-1.5"
            >
              <Play className="w-4 h-4 fill-current" />
              Build Stimuli
            </button>
          )}
          {buildError && <p className="text-xs text-console-critical font-mono">{buildError}</p>}

          <button
            onClick={() => api.downloadStudyExport().catch((e) => setBuildError(e.message))}
            className="w-full py-2 bg-console-bg hover:bg-console-header-bg border border-console-border text-console-muted hover:text-console-text rounded font-mono text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-1.5"
          >
            <Download className="w-4 h-4" />
            Export Survey Pack
          </button>
          <p className="text-[10px] text-console-muted">
            The exported JSON hides efm/ana/pc/planted — participants rate blind, exactly like the real study design.
          </p>
        </div>

        {/* Results */}
        <div className="lg:col-span-8 space-y-6" id="study-results-pane">
          {loadingResults && <div className="h-40 bg-console-panel border border-console-border rounded-md animate-pulse" />}
          {!loadingResults && resultsError && <ErrorState title="Couldn't load results" message={resultsError} onRetry={loadResults} />}
          {!loadingResults && !resultsError && !results && (
            <EmptyState title="No stimuli built yet" description="Use the panel on the left to sample real alerts and build a stimulus set." />
          )}

          {!loadingResults && !resultsError && results && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 bg-console-panel border border-console-border rounded-md p-4 shadow-md">
                <div className="flex items-center gap-2.5">
                  <Sigma className="w-5 h-5 text-console-accent shrink-0" />
                  <div>
                    <span className="text-[9px] text-console-muted uppercase font-mono block">Human-EFM correlation (E10a)</span>
                    <span className="font-mono text-lg font-black text-console-text">
                      {results.spearman_rho !== null ? `ρ=${results.spearman_rho.toFixed(2)}` : "—"}
                    </span>
                    <p className="text-[9px] text-console-muted leading-tight">
                      {results.spearman_rho !== null
                        ? `p=${results.p_value?.toFixed(3)} — higher ρ means EFM tracks human judgment.`
                        : "Needs real responses from ≥3 rated stimuli."}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <Users className="w-5 h-5 text-console-accent shrink-0" />
                  <div>
                    <span className="text-[9px] text-console-muted uppercase font-mono block">Inter-rater agreement</span>
                    <span className="font-mono text-lg font-black text-console-text">
                      {results.fleiss_kappa !== null ? `κ=${results.fleiss_kappa.toFixed(2)}` : "—"}
                    </span>
                    <p className="text-[9px] text-console-muted leading-tight">
                      {results.fleiss_kappa !== null
                        ? "Higher κ means raters agree with each other, not just with EFM."
                        : "Needs ≥2 participants rating the same stimuli."}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <FlaskConical className="w-5 h-5 text-console-accent shrink-0" />
                  <div>
                    <span className="text-[9px] text-console-muted uppercase font-mono block">Sample</span>
                    <span className="font-mono text-lg font-black text-console-text">
                      {results.n_stimuli} stimuli / {results.n_responses} responses
                    </span>
                    <p className="text-[9px] text-console-muted leading-tight">Small-sample — report honestly, don't overclaim (W4 §7).</p>
                  </div>
                </div>
              </div>

              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-2">
                <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5 border-b border-console-border pb-2">
                  <Sigma className="w-4 h-4 text-console-accent" />
                  Human Faithfulness Rating vs EFM
                </h3>
                <CorrelationScatter points={results.points} />
              </div>

              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-2">
                <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5 border-b border-console-border pb-2">
                  <Grid3x3 className="w-4 h-4 text-console-accent" />
                  Sensitivity — EFM Ranking Stability (E10b)
                </h3>
                <p className="text-[11px] text-console-muted">
                  Kendall's τ between each setting's EFM ranking and the stored (default) ranking. τ close to 1.0 means EFM isn't cherry-picked —
                  it ranks explanations the same way across reasonable parameter choices.
                </p>
                <SensitivityHeatmap sensitivity={results.sensitivity} />
              </div>

              <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-2">
                <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5 border-b border-console-border pb-2">
                  <BarChart3 className="w-4 h-4 text-console-accent" />
                  Ablation — Separating Real vs Planted (E10c)
                </h3>
                <p className="text-[11px] text-console-muted">
                  AUC for each score at separating planted (attacked) narratives from real ones. Full EFM should match or beat either term alone —
                  that's what justifies combining ANA and PC.
                </p>
                <AblationBars ablation={results.ablation_auc} />
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
