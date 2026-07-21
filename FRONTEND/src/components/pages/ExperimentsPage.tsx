/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import {
  api,
  E1Metrics,
  E1ClassMetrics,
  E2Metrics,
  E3Metrics,
  E4Metrics,
  ReplaySummary,
  DatasetKey,
  DatasetStatus,
  BaselineComparison,
} from "../../api";
import { ErrorState } from "../FeedbackStates";
import { Play, Grid, BarChart2, ShieldAlert, FileSpreadsheet, Activity, Loader2, Database, Trophy, FolderSearch, Clock } from "lucide-react";

const DATASET_ORDER: DatasetKey[] = ["cicids", "unsw", "cic_iot", "adfa"];

export function ExperimentsPage() {
  const [csvPath, setCsvPath] = useState("");
  const [model, setModel] = useState<"xgboost" | "mlp">("xgboost");
  const [running, setRunning] = useState(false);
  const [replayError, setReplayError] = useState<string | null>(null);
  const [lastReplay, setLastReplay] = useState<ReplaySummary | null>(null);

  const [dataset, setDataset] = useState<DatasetKey>("cicids");
  const [datasetStatuses, setDatasetStatuses] = useState<DatasetStatus[]>([]);
  const [baseline, setBaseline] = useState<BaselineComparison | null>(null);

  const [e1, setE1] = useState<E1Metrics | null>(null);
  const [e2, setE2] = useState<E2Metrics | null>(null);
  const [e3, setE3] = useState<E3Metrics | null>(null);
  const [e4, setE4] = useState<E4Metrics | null>(null);
  const [metricsError, setMetricsError] = useState<string | null>(null);
  const [loadingMetrics, setLoadingMetrics] = useState(true);

  const isDatasetAvailable = (key: DatasetKey) => {
    const row = datasetStatuses.find((r) => r.dataset === key);
    return row?.available ?? key === "cicids";
  };

  const loadMetrics = async (forDataset: DatasetKey = dataset) => {
    // Never call the metrics endpoints for a dataset we already know isn't
    // installed — this is a real, known state, not something worth a network
    // round trip (or a 503) to discover.
    if (!isDatasetAvailable(forDataset)) {
      setE1(null);
      setE2(null);
      setE3(null);
      setE4(null);
      setMetricsError(null);
      setLoadingMetrics(false);
      return;
    }
    setLoadingMetrics(true);
    try {
      const [e1r, e2r, e3r, e4r] = await Promise.all([
        api.getE1Metrics(forDataset).catch(() => null),
        api.getE2Metrics(forDataset).catch(() => null),
        api.getE3Metrics(forDataset).catch(() => null),
        api.getE4Metrics(forDataset).catch(() => null),
      ]);
      setE1(e1r);
      setE2(e2r);
      setE3(e3r);
      setE4(e4r);
      setMetricsError(null);
    } catch (e: any) {
      setMetricsError(e.message || "Couldn't load metrics.");
    } finally {
      setLoadingMetrics(false);
    }
  };

  useEffect(() => {
    api
      .getDatasetStatus()
      .then((rows) => {
        setDatasetStatuses(rows);
        loadMetrics("cicids");
      })
      .catch(() => {
        setDatasetStatuses([]);
        loadMetrics("cicids");
      });
    api.getBaselineComparison().then(setBaseline).catch(() => setBaseline(null));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleSelectDataset = (key: DatasetKey) => {
    setDataset(key);
    loadMetrics(key);
  };

  const selectedRow = datasetStatuses.find((r) => r.dataset === dataset);
  const selectedAvailable = isDatasetAvailable(dataset);

  const handleStartReplay = async () => {
    if (!csvPath.trim()) {
      setReplayError("Enter a real .csv or .parquet path reachable inside the backend container (e.g. /data/RAW_INSCOPE/...).");
      return;
    }
    setRunning(true);
    setReplayError(null);
    try {
      // Real replay is synchronous — this can take a while against a real
      // dataset with live Ollama narration. No progress bar exists because
      // no job-status endpoint exists; this await genuinely blocks.
      const summary = await api.startReplay(csvPath, model);
      setLastReplay(summary);
      await loadMetrics();
    } catch (e: any) {
      setReplayError(e.message || "Replay failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleExportCSV = (exp: "E1" | "E2" | "E3" | "E4") => {
    api.downloadMetricsCsv(exp).catch((e) => console.error(e));
  };

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="experiments-view-main">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">Replay &amp; Research Lab</h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Replay real attack files through the live pipeline and extract E1-E4 validation figures
        </p>
      </div>

      <div className="bg-console-panel border border-console-border rounded-md p-3.5 flex flex-wrap items-center gap-2" id="dataset-switcher">
        <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold flex items-center gap-1.5 mr-1">
          <Database className="w-3.5 h-3.5" />
          Dataset
        </span>
        {DATASET_ORDER.map((key) => {
          const row = datasetStatuses.find((r) => r.dataset === key);
          const available = row?.available ?? key === "cicids";
          const isActive = dataset === key;
          return (
            <button
              key={key}
              onClick={() => handleSelectDataset(key)}
              className={`flex items-center gap-1.5 px-3 py-1.5 rounded font-mono text-[10px] font-bold uppercase tracking-wider border transition-colors ${
                isActive
                  ? available
                    ? "bg-console-accent-dim text-console-accent border-console-accent/40"
                    : "bg-amber-500/10 text-console-warning border-console-warning/40"
                  : "border-console-border text-console-muted hover:text-console-text"
              }`}
            >
              {row?.label ?? key}
              {!available && (
                <span className="px-1.5 py-0.5 rounded bg-console-bg border border-console-border/60 text-[8px] text-console-muted normal-case tracking-normal">
                  Not Installed
                </span>
              )}
            </button>
          );
        })}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-4 bg-console-panel border border-[#253346] rounded-md p-5 shadow-md space-y-5" id="simulation-playback-card">
          <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
            <h2 className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-[#F85149]" />
              Replay Console
            </h2>
          </div>

          {selectedAvailable ? (
          <div className="space-y-4">
            <div className="space-y-1">
              <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Dataset Path (inside backend container)</label>
              <input
                type="text"
                disabled={running}
                value={csvPath}
                onChange={(e) => setCsvPath(e.target.value)}
                placeholder="/data/RAW_INSCOPE/DoS-Wednesday-no-metadata.parquet"
                className="w-full p-2 bg-[#0F1620] border border-[#253346] rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] disabled:opacity-50"
              />
              <p className="text-[10px] text-console-muted">No dataset-listing endpoint exists — this is a real path, not a picked-from-a-list mock.</p>
            </div>

            <div className="space-y-1">
              <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Model</label>
              <select disabled={running} value={model} onChange={(e) => setModel(e.target.value as "xgboost" | "mlp")} className="w-full p-2 bg-[#0F1620] border border-[#253346] rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] disabled:opacity-50">
                <option value="xgboost">XGBoost (primary)</option>
                <option value="mlp">MLP (baseline)</option>
              </select>
            </div>

            {running ? (
              <div className="p-3 bg-[#112415] border border-[#224424] rounded-md space-y-2">
                <div className="flex items-center gap-2 text-xs font-mono text-[#3FB950] font-bold">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>REPLAY RUNNING — this blocks until every flow is processed (real SHAP + real LLM narration per alert; can take minutes)</span>
                </div>
              </div>
            ) : (
              <button
                onClick={handleStartReplay}
                className="w-full py-2 bg-[#122416] hover:bg-[#1c3a21] border border-[#3FB950] text-[#3FB950] rounded font-mono text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-1.5 transition-colors"
              >
                <Play className="w-4 h-4 fill-current" />
                Start Replay
              </button>
            )}

            {replayError && <p className="text-xs text-console-critical font-mono">{replayError}</p>}

            {lastReplay && (
              <div className="p-3 bg-[#0F1620] border border-[#253346] rounded-md text-xs font-mono space-y-1">
                <div className="flex justify-between">
                  <span className="text-console-muted">Flows processed:</span>
                  <span className="text-console-text font-bold">{lastReplay.flows_processed}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-console-muted">Alerts raised:</span>
                  <span className="text-console-positive font-bold">{lastReplay.alerts_raised}</span>
                </div>
              </div>
            )}
          </div>
          ) : (
            <div className="space-y-3 py-2" id="dataset-awaiting-placeholder">
              <div className="flex items-center gap-2">
                <FolderSearch className="w-8 h-8 text-console-warning shrink-0" />
                <div>
                  <span className="block font-display font-bold text-xs uppercase tracking-wider text-console-warning">Awaiting Dataset</span>
                  <span className="block font-mono text-[9px] text-console-muted">{selectedRow?.label ?? dataset}</span>
                </div>
              </div>
              <p className="text-[11px] text-console-text leading-relaxed">
                This dataset is not currently installed. Place the required files in the specified directory to enable support.
              </p>
              <div className="p-2.5 bg-[#0F1620] border border-console-border rounded-md">
                <span className="block font-mono text-[9px] text-console-muted uppercase tracking-wider mb-1">Expected path</span>
                <span className="block font-mono text-[10px] text-console-text break-all">{selectedRow?.expected_path ?? "—"}</span>
              </div>
              <p className="text-[10px] text-console-muted italic">
                Replay and metrics for this dataset are disabled until real data is detected here — no code changes or redeployment needed once it is.
              </p>
            </div>
          )}
        </div>

        <div className="lg:col-span-8 space-y-6" id="experiments-metrics-pane">
          {!selectedAvailable && (
            <div className="bg-console-panel border border-console-border rounded-md p-8 flex flex-col items-center justify-center text-center gap-3" id="metrics-awaiting-dataset">
              <Clock className="w-8 h-8 text-console-muted" />
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text">Dataset Not Found</span>
              <p className="text-[11px] text-console-muted max-w-md leading-relaxed">
                E1–E4 validation figures for <span className="text-console-text font-bold">{selectedRow?.label ?? dataset}</span> will appear here
                automatically once its files are placed at the expected path — no code changes or redeployment required.
              </p>
            </div>
          )}

          {selectedAvailable && loadingMetrics && <div className="h-40 bg-console-panel border border-console-border rounded-md animate-pulse" />}

          {selectedAvailable && !loadingMetrics && metricsError && <ErrorState title="Couldn't load metrics" message={metricsError} onRetry={loadMetrics} />}

          {selectedAvailable && !loadingMetrics && !metricsError && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              {/* E1 */}
              <div className="bg-console-panel border border-[#253346] rounded-md p-4 shadow-md space-y-4">
                <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
                  <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-[#E6EDF3] flex items-center gap-1.5">
                    <Grid className="w-4.5 h-4.5 text-[#4C8DFF]" />
                    E1: Detection
                  </h3>
                  <button onClick={() => handleExportCSV("E1")} className="text-console-muted hover:text-console-accent" title="Export CSV">
                    <FileSpreadsheet className="w-4 h-4" />
                  </button>
                </div>

                {e1 ? (
                  <div className="space-y-2">
                    <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block">XGBoost per-class F1:</span>
                    <div className="bg-[#0F1620] p-2 border border-[#253346] rounded-md space-y-1 font-mono text-[11px]">
                      {(Object.entries(e1.xgboost.per_class) as [string, E1ClassMetrics][]).map(([cls, m]) => (
                        <div key={cls} className="flex justify-between">
                          <span className="text-console-text truncate max-w-[140px]">{cls}</span>
                          <span className="text-console-positive font-bold">{(m.f1 * 100).toFixed(1)}%</span>
                        </div>
                      ))}
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-console-muted italic">No E1 metrics yet — run train.py.</p>
                )}
              </div>

              {/* E2 */}
              <div className="bg-console-panel border border-[#253346] rounded-md p-4 shadow-md space-y-4">
                <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
                  <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-[#E6EDF3] flex items-center gap-1.5">
                    <BarChart2 className="w-4.5 h-4.5 text-[#D29922]" />
                    E2: Perturbation
                  </h3>
                  <button onClick={() => handleExportCSV("E2")} className="text-console-muted hover:text-console-accent" title="Export CSV">
                    <FileSpreadsheet className="w-4 h-4" />
                  </button>
                </div>

                {e2 && e2.table.length > 0 ? (
                  <div className="bg-[#0F1620] p-2 border border-[#253346] rounded-md space-y-1 font-mono text-[11px]">
                    {e2.table.map((row) => (
                      <div key={row.class} className="flex justify-between">
                        <span className="text-console-text truncate max-w-[140px]">{row.class}</span>
                        <span className="text-console-positive font-bold">{(row.flip_rate * 100).toFixed(0)}% flip</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-console-muted italic">No perturbation data yet — replay some alerts first.</p>
                )}
              </div>

              {/* E3 */}
              <div className="bg-console-panel border border-[#253346] rounded-md p-4 shadow-md space-y-4">
                <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
                  <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-[#E6EDF3] flex items-center gap-1.5">
                    <BarChart2 className="w-4.5 h-4.5 text-[#4C8DFF]" />
                    E3: EFM
                  </h3>
                  <button onClick={() => handleExportCSV("E3")} className="text-console-muted hover:text-console-accent" title="Export CSV">
                    <FileSpreadsheet className="w-4 h-4" />
                  </button>
                </div>

                {e3 && e3.count > 0 ? (
                  <div className="space-y-2 font-mono text-xs">
                    <div className="flex justify-between items-center">
                      <span className="text-console-muted">Avg EFM (n={e3.count}):</span>
                      <span className="text-console-positive font-black">{((e3.avg_efm ?? 0) * 100).toFixed(1)}%</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-console-warning font-bold">Flagged rate:</span>
                      <span className="text-console-warning font-black">{((e3.flagged_rate ?? 0) * 100).toFixed(1)}%</span>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-console-muted italic">No narratives yet.</p>
                )}
              </div>

              {/* E4 */}
              <div className="bg-console-panel border border-[#253346] rounded-md p-4 shadow-md space-y-4">
                <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
                  <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-[#E6EDF3] flex items-center gap-1.5">
                    <ShieldAlert className="w-4.5 h-4.5 text-[#3FB950]" />
                    E4: Prevention Validity
                  </h3>
                  <button onClick={() => handleExportCSV("E4")} className="text-console-muted hover:text-console-accent" title="Export CSV">
                    <FileSpreadsheet className="w-4 h-4" />
                  </button>
                </div>

                {e4 ? (
                  <div className="space-y-2 font-mono text-xs">
                    <div className="flex justify-between items-center border-b border-[#253346]/40 pb-1.5">
                      <span className="text-console-muted">Valid justification rate:</span>
                      <span className="text-console-text font-bold">{(e4.valid_justification_rate * 100).toFixed(1)}%</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-[#4C8DFF] font-bold">Rollback success rate:</span>
                      <span className="text-[#4C8DFF] font-black">{e4.rollback_success_rate !== null ? `${(e4.rollback_success_rate * 100).toFixed(1)}%` : "—"}</span>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-console-muted italic">No actions yet.</p>
                )}
              </div>
            </div>
          )}
        </div>
      </div>

      {baseline && (
        <div className="bg-console-panel border border-[#253346] rounded-md p-4 shadow-md space-y-4" id="baseline-comparison-card">
          <div className="border-b border-[#253346] pb-2 flex items-center justify-between">
            <h3 className="font-display font-semibold text-xs uppercase tracking-wider text-[#E6EDF3] flex items-center gap-1.5">
              <Trophy className="w-4.5 h-4.5 text-console-accent" />
              Baseline Comparison — SENTINELX vs Gaspar 2024 (ADFA-LD, E12d)
            </h3>
          </div>

          {!baseline.available && (
            <div className="flex items-start gap-2.5 p-3 bg-amber-500/10 border border-console-warning/30 rounded-md">
              <Clock className="w-4 h-4 text-console-warning shrink-0 mt-0.5" />
              <div>
                <span className="block font-display font-bold text-xs uppercase tracking-wider text-console-warning">Benchmark Data Not Available</span>
                <span className="block text-[11px] text-console-text mt-1 leading-relaxed">{baseline.note}</span>
              </div>
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse font-mono text-xs">
              <thead>
                <tr className="text-console-muted uppercase text-[10px] border-b border-console-border">
                  <th className="py-1.5 pr-4">Metric</th>
                  <th className="py-1.5 pr-4">SENTINELX</th>
                  <th className="py-1.5 pr-4">{baseline.gaspar_2024 ? "Gaspar 2024" : "Gaspar 2024 (awaiting reference metrics)"}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-console-border/60">
                {(["accuracy", "precision", "recall", "specificity", "f1"] as const).map((metric) => (
                  <tr key={metric}>
                    <td className="py-1.5 pr-4 text-console-muted uppercase">{metric}</td>
                    <td className="py-1.5 pr-4 text-console-text font-bold">
                      {baseline.sentinelx ? `${(baseline.sentinelx[metric] * 100).toFixed(1)}%` : "—"}
                    </td>
                    <td className="py-1.5 pr-4 text-console-text font-bold">
                      {baseline.gaspar_2024 ? `${(baseline.gaspar_2024[metric] * 100).toFixed(1)}%` : "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="space-y-1.5">
            <span className="font-mono text-[10px] uppercase text-console-muted tracking-wider block">What SENTINELX adds beyond the baseline</span>
            <ul className="space-y-1">
              {baseline.sentinelx_adds.map((item) => (
                <li key={item} className="text-[11px] text-console-text flex items-start gap-1.5">
                  <span className="text-console-positive">+</span>
                  {item}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
