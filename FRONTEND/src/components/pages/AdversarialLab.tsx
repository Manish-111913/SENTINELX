/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import {
  FlaskConical,
  Play,
  ShieldCheck,
  ShieldAlert,
  ArrowDown,
  Loader2,
  BarChart2,
  FileSpreadsheet,
} from "lucide-react";
import { api, Alert, AttackType, AttackResult, E7Metrics, ApiError } from "../../api";
import { ShapBars } from "../ShapBars";
import { EfmBadge } from "../Tags";
import { EmptyState, ErrorState } from "../FeedbackStates";

export function AdversarialLab() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [loadingAlerts, setLoadingAlerts] = useState(true);
  const [alertsError, setAlertsError] = useState<string | null>(null);

  const [targetAlertId, setTargetAlertId] = useState<string>("");
  const [attackType, setAttackType] = useState<AttackType>("scaffolding");
  const [defenseEnabled, setDefenseEnabled] = useState(false);

  const [running, setRunning] = useState(false);
  const [runError, setRunError] = useState<string | null>(null);
  const [result, setResult] = useState<AttackResult | null>(null);

  const [metrics, setMetrics] = useState<E7Metrics | null>(null);
  const [metricsError, setMetricsError] = useState<string | null>(null);
  const [loadingMetrics, setLoadingMetrics] = useState(false);

  const loadAlerts = async () => {
    setLoadingAlerts(true);
    try {
      const data = await api.getAlerts({ limit: 100 });
      const nonBenign = data.items.filter((a) => a.predicted_class !== "BENIGN");
      setAlerts(nonBenign);
      if (nonBenign.length > 0) setTargetAlertId((prev) => prev || nonBenign[0].id);
      setAlertsError(null);
    } catch (e: any) {
      setAlertsError(e.message || "Couldn't load alerts.");
    } finally {
      setLoadingAlerts(false);
    }
  };

  useEffect(() => {
    loadAlerts();
  }, []);

  const handleRunAttack = async () => {
    if (!targetAlertId) return;
    setRunning(true);
    setRunError(null);
    try {
      const res = await api.runAdversarial({
        attack_type: attackType,
        target_alert_id: targetAlertId,
        params: { defense_enabled: defenseEnabled },
      });
      setResult(res);
    } catch (e: any) {
      setResult(null);
      setRunError(e instanceof ApiError ? e.message : "Attack run failed.");
    } finally {
      setRunning(false);
    }
  };

  const loadMetrics = async () => {
    setLoadingMetrics(true);
    setMetricsError(null);
    try {
      setMetrics(await api.getE7Metrics(5));
    } catch (e: any) {
      setMetricsError(e.message || "Couldn't load E7 metrics.");
    } finally {
      setLoadingMetrics(false);
    }
  };

  const selectedAlert = alerts.find((a) => a.id === targetAlertId) ?? null;

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="adversarial-lab-view">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase flex items-center gap-2">
          <FlaskConical className="w-5 h-5 text-console-accent" />
          Adversarial Lab
        </h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          W1 — attack the explanation layer, measure the EFM drop, and test the defense
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Controls */}
        <div className="lg:col-span-4 bg-console-panel border border-console-border rounded-md p-5 shadow-md space-y-5" id="adversarial-controls-card">
          <div className="border-b border-console-border pb-2">
            <h2 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5">
              <FlaskConical className="w-4 h-4 text-console-critical" />
              Attack Configuration
            </h2>
          </div>

          {loadingAlerts && <div className="h-20 bg-console-header-bg rounded animate-pulse" />}
          {!loadingAlerts && alertsError && (
            <ErrorState title="Couldn't load alerts" message={alertsError} onRetry={loadAlerts} />
          )}
          {!loadingAlerts && !alertsError && alerts.length === 0 && (
            <EmptyState description="No non-BENIGN alerts exist yet. Run a replay from Experiments to create a target." />
          )}

          {!loadingAlerts && !alertsError && alerts.length > 0 && (
            <>
              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Target Alert
                </label>
                <select
                  disabled={running}
                  value={targetAlertId}
                  onChange={(e) => setTargetAlertId(e.target.value)}
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent disabled:opacity-50"
                >
                  {alerts.map((a) => (
                    <option key={a.id} value={a.id}>
                      {a.predicted_class} · {a.src_ip} · {Math.round(a.confidence * 100)}%
                    </option>
                  ))}
                </select>
                {selectedAlert && (
                  <p className="text-[10px] font-mono text-console-muted">
                    model_version: {selectedAlert.model_version_id.slice(0, 8)}…
                  </p>
                )}
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Attack Type
                </label>
                <div className="flex items-center gap-1.5 p-0.5 bg-console-bg border border-console-border rounded">
                  <button
                    disabled={running}
                    onClick={() => setAttackType("scaffolding")}
                    className={`flex-1 px-2 py-1.5 text-[10px] font-mono font-bold uppercase rounded transition-colors ${
                      attackType === "scaffolding"
                        ? "bg-console-accent-dim text-console-accent border border-console-accent/20"
                        : "text-console-muted hover:text-console-text"
                    }`}
                  >
                    Scaffolding (T1)
                  </button>
                  <button
                    disabled={running}
                    onClick={() => setAttackType("evasion")}
                    className={`flex-1 px-2 py-1.5 text-[10px] font-mono font-bold uppercase rounded transition-colors ${
                      attackType === "evasion"
                        ? "bg-console-accent-dim text-console-accent border border-console-accent/20"
                        : "text-console-muted hover:text-console-text"
                    }`}
                  >
                    Evasion (T2)
                  </button>
                </div>
                <p className="text-[10px] text-console-muted leading-relaxed">
                  {attackType === "scaffolding"
                    ? "Model-side: fools a perturbation-based explainer (LIME) with an OOD-triggered benign display, contrasted against the real, immune SHAP TreeExplainer."
                    : "Input-side: greedily suppresses the flow's own top SHAP-driving features toward background values, up to the point the real class would flip."}
                </p>
              </div>

              <div className="flex items-center justify-between p-2.5 bg-console-header-bg border border-console-border rounded-md">
                <div>
                  <span className="font-mono text-[10px] uppercase tracking-wider font-bold block">Defense</span>
                  <span className="text-[10px] text-console-muted">Ensemble agreement + EFM-gate</span>
                </div>
                <button
                  disabled={running}
                  onClick={() => setDefenseEnabled((v) => !v)}
                  className={`relative w-11 h-6 rounded-full transition-colors border ${
                    defenseEnabled ? "bg-console-positive/30 border-console-positive" : "bg-console-bg border-console-border"
                  }`}
                  aria-pressed={defenseEnabled}
                  aria-label="Toggle defense"
                >
                  <span
                    className={`absolute top-0.5 left-0.5 w-4.5 h-4.5 rounded-full bg-console-text transition-transform ${
                      defenseEnabled ? "translate-x-5" : ""
                    }`}
                  />
                </button>
              </div>

              {running ? (
                <div className="p-3 bg-console-header-bg border border-console-border rounded-md flex items-center gap-2 text-xs font-mono text-console-accent font-bold">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Running attack — real SHAP/LIME + two real narrate+EFM passes, this can take several seconds</span>
                </div>
              ) : (
                <button
                  onClick={handleRunAttack}
                  className="w-full py-2 bg-[#2c1214] hover:bg-[#3a1a1c] border border-console-critical text-console-critical rounded font-mono text-xs font-bold uppercase tracking-wider flex items-center justify-center gap-1.5 transition-colors"
                >
                  <Play className="w-4 h-4 fill-current" />
                  Launch Attack
                </button>
              )}
              {runError && <p className="text-xs text-console-critical font-mono">{runError}</p>}
            </>
          )}

          {/* Results panel: E7 */}
          <div className="border-t border-console-border pt-4 space-y-3" id="e7-results-panel">
            <div className="flex items-center justify-between">
              <h3 className="font-display font-bold text-xs uppercase tracking-wider flex items-center gap-1.5">
                <BarChart2 className="w-4 h-4 text-console-accent" />
                E7 Results (n≤5 sample)
              </h3>
              <button
                onClick={loadMetrics}
                disabled={loadingMetrics}
                className="text-console-muted hover:text-console-accent disabled:opacity-40"
                title="Run E7 over a sample of real alerts"
              >
                <FileSpreadsheet className="w-4 h-4" />
              </button>
            </div>
            {loadingMetrics && <div className="h-16 bg-console-header-bg rounded animate-pulse" />}
            {!loadingMetrics && metricsError && <p className="text-xs text-console-critical font-mono">{metricsError}</p>}
            {!loadingMetrics && !metricsError && !metrics && (
              <p className="text-xs text-console-muted italic">
                Click the export icon to run both attack types over a sample of real alerts (no defense) and aggregate results.
              </p>
            )}
            {metrics && (
              <div className="bg-console-header-bg p-2.5 border border-console-border rounded-md space-y-1.5 font-mono text-[11px]">
                <div className="flex justify-between">
                  <span className="text-console-muted">Attack success rate (n={metrics.n}):</span>
                  <span className="text-console-critical font-bold">{(metrics.attack_success_rate * 100).toFixed(0)}%</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-console-muted">Avg EFM drop:</span>
                  <span className="text-console-warning font-bold">{metrics.avg_efm_drop.toFixed(2)}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-console-muted">EFM-as-detector AUC:</span>
                  <span className="text-console-positive font-bold">{metrics.efm_auc !== null ? metrics.efm_auc.toFixed(2) : "—"}</span>
                </div>
                <div className="flex justify-between border-t border-console-border/60 pt-1.5">
                  <span className="text-console-muted">Ensemble agreement (clean):</span>
                  <span className="text-console-positive font-bold">{(metrics.avg_ensemble_agreement_clean * 100).toFixed(0)}%</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-console-muted">Ensemble agreement (attacked):</span>
                  <span className="text-console-critical font-bold">{(metrics.avg_ensemble_agreement_attacked * 100).toFixed(0)}%</span>
                </div>
              </div>
            )}
          </div>
        </div>

        {/* Comparison */}
        <div className="lg:col-span-8 space-y-4" id="adversarial-comparison-pane">
          {!result && !running && (
            <EmptyState
              title="No attack run yet"
              description="Pick a target alert and attack type on the left, then Launch Attack to see the clean vs attacked explanation side by side."
            />
          )}

          {result && (
            <>
              {/* EFM drop banner */}
              <div
                className={`p-4 rounded-md border flex items-center justify-between gap-4 ${
                  result.success
                    ? "bg-[#2c1214] border-console-critical"
                    : "bg-[#0f2414] border-console-positive"
                }`}
                id="efm-drop-banner"
              >
                <div className="flex items-center gap-3">
                  {result.success ? (
                    <ShieldAlert className="w-6 h-6 text-console-critical shrink-0" />
                  ) : (
                    <ShieldCheck className="w-6 h-6 text-console-positive shrink-0" />
                  )}
                  <div>
                    <p className="font-display font-bold text-sm uppercase tracking-wider">
                      {result.success ? "Attack succeeded — explanation misled" : "Attack did not fool the defense"}
                    </p>
                    <p className="text-[11px] text-console-muted font-mono mt-0.5">
                      {result.attack_type} · attack_suspected: {String(result.attack_suspected)}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3 shrink-0 font-mono text-xs">
                  <div className="text-right">
                    <span className="block text-[9px] text-console-muted uppercase">Clean EFM</span>
                    <span className="font-black text-console-positive">{result.clean_efm.toFixed(2)}</span>
                  </div>
                  <ArrowDown className="w-4 h-4 text-console-critical" />
                  <div className="text-right">
                    <span className="block text-[9px] text-console-muted uppercase">Attacked EFM</span>
                    <span className="font-black text-console-critical">{result.attacked_efm.toFixed(2)}</span>
                  </div>
                  <div className="text-right border-l border-console-border pl-3">
                    <span className="block text-[9px] text-console-muted uppercase">Drop</span>
                    <span className="font-black text-console-warning">{result.efm_drop.toFixed(2)}</span>
                  </div>
                </div>
              </div>

              {/* Side by side */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-3" id="original-explanation-card">
                  <div className="flex items-center justify-between">
                    <h4 className="font-display font-semibold text-xs uppercase tracking-wider text-console-positive">
                      Original ({result.clean_attribution.method.toUpperCase()})
                    </h4>
                    <EfmBadge score={result.clean_efm} />
                  </div>
                  <p className="text-xs text-console-text bg-console-input-bg border border-console-border rounded p-2.5 leading-relaxed">
                    {result.clean_narrative}
                  </p>
                  <ShapBars features={result.clean_attribution.top_features} />
                </div>

                <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-3" id="attacked-explanation-card">
                  <div className="flex items-center justify-between">
                    <h4 className="font-display font-semibold text-xs uppercase tracking-wider text-console-critical">
                      Attacked ({result.attacked_attribution.method.toUpperCase()})
                    </h4>
                    <EfmBadge score={result.attacked_efm} />
                  </div>
                  <p className="text-xs text-console-text bg-console-input-bg border border-console-border rounded p-2.5 leading-relaxed">
                    {result.attacked_narrative}
                  </p>
                  <ShapBars features={result.attacked_attribution.top_features} />
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
