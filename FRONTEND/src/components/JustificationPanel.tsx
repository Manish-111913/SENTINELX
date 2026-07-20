/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useEffect } from "react";
import {
  AlertCircle,
  ArrowRight,
  Terminal,
  RefreshCcw,
  FileText,
  Sliders,
  Info,
  Zap,
  Layers,
  ThumbsUp,
  ThumbsDown
} from "lucide-react";
import { api, ApiError, TopFeature, Justification, Narrative, Action, ThreatTechnique, severityBand } from "../api";
import { ShapBars } from "./ShapBars";
import { EfmBadge, SeverityTag, TechniqueChip, StatusTag } from "./Tags";

interface JustificationPanelProps {
  alertId: string;
  predictedClass: string;
  confidence: number;
  severity: number; // raw 0..1
  status?: string;
  justification: Justification | null; // null while the async narrate+EFM worker hasn't produced one yet
  footerActions?: React.ReactNode;
  onNavigate?: (page: string, params?: any) => void;
}

export const JustificationPanel: React.FC<JustificationPanelProps> = ({
  alertId,
  predictedClass,
  confidence,
  severity,
  status,
  justification,
  footerActions,
  onNavigate
}) => {
  const [method, setMethod] = useState<"shap" | "lime">("shap");
  const [evidenceFeatures, setEvidenceFeatures] = useState<TopFeature[]>([]);
  const [loadingEvidence, setLoadingEvidence] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);

  const [audience, setAudience] = useState<"analyst" | "exec">("analyst");
  const [narrative, setNarrative] = useState<Narrative | null>(null);
  const [loadingNarrative, setLoadingNarrative] = useState(false);
  const [feedbackSent, setFeedbackSent] = useState<"faithful" | "unfaithful" | null>(null);

  const [technique, setTechnique] = useState<ThreatTechnique | null>(null);

  const [disabledFeatures, setDisabledFeatures] = useState<string[]>([]);
  const [perturbationResult, setPerturbationResult] = useState<{
    running: boolean;
    changed: boolean;
    original: { predicted_class: string; confidence: number };
    perturbed: { predicted_class: string; confidence: number };
  } | null>(null);

  const [relatedActions, setRelatedActions] = useState<Action[]>([]);

  const techniqueId = justification?.evidence.attack_technique.split(" ")[0] ?? null;
  const efm = justification?.faithfulness.efm ?? narrative?.efm ?? null;
  const flagged = justification?.faithfulness.flagged ?? narrative?.flagged ?? false;

  // Reset per-alert state
  useEffect(() => {
    setMethod("shap");
    setAudience("analyst");
    setDisabledFeatures([]);
    setPerturbationResult(null);
    setFeedbackSent(null);
  }, [alertId]);

  // SHAP/LIME evidence
  useEffect(() => {
    let cancelled = false;
    setLoadingEvidence(true);
    setEvidenceError(null);
    api
      .getExplanation(alertId, method)
      .then((attribution) => {
        if (!cancelled) setEvidenceFeatures(attribution.top_features);
      })
      .catch((err) => {
        if (!cancelled) setEvidenceError(err instanceof ApiError ? err.message : "Couldn't load explanation.");
      })
      .finally(() => {
        if (!cancelled) setLoadingEvidence(false);
      });
    return () => {
      cancelled = true;
    };
  }, [alertId, method]);

  // Narrative (audience-tailored)
  useEffect(() => {
    let cancelled = false;
    setLoadingNarrative(true);
    api
      .getNarrative(alertId, audience)
      .then((n) => {
        if (!cancelled) setNarrative(n);
      })
      .catch(() => {
        if (!cancelled) setNarrative(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingNarrative(false);
      });
    return () => {
      cancelled = true;
    };
  }, [alertId, audience]);

  // Full ATT&CK technique detail (id/name/tactic/mitigation)
  useEffect(() => {
    if (!techniqueId) {
      setTechnique(null);
      return;
    }
    let cancelled = false;
    api
      .getThreatTechniques()
      .then((all) => {
        if (!cancelled) setTechnique(all.find((t) => t.technique_id === techniqueId) ?? null);
      })
      .catch(() => {
        if (!cancelled) setTechnique(null);
      });
    return () => {
      cancelled = true;
    };
  }, [techniqueId]);

  // Actions spawned by this alert
  useEffect(() => {
    let cancelled = false;
    api
      .getActions({ alertId })
      .then((page) => {
        if (!cancelled) setRelatedActions(page.items);
      })
      .catch(() => {
        if (!cancelled) setRelatedActions([]);
      });
    return () => {
      cancelled = true;
    };
  }, [alertId]);

  const runPerturbationTest = async () => {
    if (disabledFeatures.length === 0) return;
    setPerturbationResult({
      running: true,
      changed: false,
      original: { predicted_class: "", confidence: 0 },
      perturbed: { predicted_class: "", confidence: 0 },
    });
    try {
      const res = await api.postPerturb(alertId, disabledFeatures, "remove");
      setPerturbationResult({
        running: false,
        changed: res.changed,
        original: res.original,
        perturbed: res.perturbed,
      });
    } catch (err) {
      setPerturbationResult(null);
      console.error("Perturbation failed", err);
    }
  };

  const toggleFeatureDisable = (featureName: string) => {
    setDisabledFeatures((prev) => (prev.includes(featureName) ? prev.filter((f) => f !== featureName) : [...prev, featureName]));
  };

  const sendFeedback = async (verdict: "faithful" | "unfaithful") => {
    if (!narrative) return;
    try {
      await api.submitNarrativeFeedback(narrative.id, verdict);
      setFeedbackSent(verdict);
    } catch (err) {
      console.error("Feedback submission failed", err);
    }
  };

  const isEfmBelowThreshold = flagged || (efm !== null && efm < 0.6);
  const riskBand = justification?.risk_band ?? severityBand(severity);

  return (
    <div
      className={`bg-console-panel border rounded-md shadow-lg overflow-hidden transition-all ${
        isEfmBelowThreshold ? "border-l-4 border-l-console-warning border-console-border" : "border-console-border"
      }`}
      id={`justification-panel-${alertId}`}
    >
      {/* 1. Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between p-4 bg-console-header-bg border-b border-console-border gap-3">
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center flex-wrap gap-2">
            <span className="font-display font-bold text-sm tracking-wider uppercase text-console-text">
              {justification ? justification.action_type.replace(/_/g, " ") : `Detection: ${predictedClass}`}
            </span>
            {justification && (
              <span className="font-mono text-xs px-2 py-0.5 rounded bg-console-bg text-console-text border border-console-border truncate select-all" title="Target entity">
                {justification.target}
              </span>
            )}
            {status && <StatusTag status={status} />}
          </div>
          <p className="font-sans text-[11px] text-console-muted">
            Alert ID: <span className="font-mono">{alertId}</span>
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex flex-col text-right">
            <span className="font-sans text-[10px] text-console-muted uppercase tracking-wider">CONFIDENCE</span>
            <span className="font-mono text-lg font-extrabold text-console-text">{Math.round(confidence * 100)}%</span>
          </div>
          <SeverityTag severity={riskBand.toLowerCase() as any} />
        </div>
      </div>

      {/* 2. Main Content Sections */}
      <div className="p-4 space-y-6">
        {/* SECTION A: Model Narrative & Audience Control */}
        <div className="space-y-3">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <div className="flex items-center flex-wrap gap-2.5">
              <div className="flex items-center gap-2">
                <Terminal className="w-4 h-4 text-console-accent" />
                <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider">Explanation narrative (LLM reasoning)</span>
              </div>
              {efm !== null && <EfmBadge score={efm} />}
            </div>

            <div className="flex items-center gap-1.5 p-0.5 bg-console-bg border border-console-border rounded">
              <button
                onClick={() => setAudience("analyst")}
                className={`px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded transition-colors ${
                  audience === "analyst" ? "bg-console-accent-dim text-console-accent border border-console-accent/20" : "text-console-muted hover:text-console-text"
                }`}
              >
                Analyst
              </button>
              <button
                onClick={() => setAudience("exec")}
                className={`px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded transition-colors ${
                  audience === "exec" ? "bg-console-accent-dim text-console-accent border border-console-accent/20" : "text-console-muted hover:text-console-text"
                }`}
              >
                Executive
              </button>
            </div>
          </div>

          <div className="p-3 bg-console-input-bg border border-console-border rounded-md relative min-h-[72px]">
            {loadingNarrative && (
              <div className="absolute inset-0 flex items-center justify-center bg-console-input-bg/80">
                <div className="w-4 h-4 border-2 border-t-console-accent border-r-transparent animate-spin rounded-full"></div>
              </div>
            )}
            {!loadingNarrative && !narrative && (
              <p className="font-sans text-xs text-console-muted italic">
                No {audience} narrative generated yet — the narration worker may still be running, or hasn't produced this audience.
              </p>
            )}
            {narrative && <p className="font-sans text-xs text-console-text leading-relaxed">{narrative.text}</p>}

            {isEfmBelowThreshold && narrative && (
              <div className="mt-3 flex items-start gap-2 p-2 rounded bg-amber-500/10 border border-console-warning/20">
                <AlertCircle className="w-4 h-4 text-console-warning shrink-0 mt-0.5" />
                <p className="font-sans text-[11px] text-console-text leading-relaxed">
                  <span className="font-semibold text-console-warning">Low-confidence explanation — review before trusting.</span> SHAP feature contributions mismatch natural language claims.
                </p>
              </div>
            )}

            {narrative && (
              <div className="mt-3 flex items-center gap-2 border-t border-console-border pt-2">
                <span className="font-mono text-[9px] text-console-muted uppercase">Faithful?</span>
                <button
                  onClick={() => sendFeedback("faithful")}
                  disabled={feedbackSent !== null}
                  className={`p-1 rounded border transition-colors disabled:opacity-40 ${
                    feedbackSent === "faithful" ? "bg-console-positive/20 border-console-positive text-console-positive" : "border-console-border text-console-muted hover:text-console-positive"
                  }`}
                >
                  <ThumbsUp className="w-3 h-3" />
                </button>
                <button
                  onClick={() => sendFeedback("unfaithful")}
                  disabled={feedbackSent !== null}
                  className={`p-1 rounded border transition-colors disabled:opacity-40 ${
                    feedbackSent === "unfaithful" ? "bg-console-critical/20 border-console-critical text-console-critical" : "border-console-border text-console-muted hover:text-console-critical"
                  }`}
                >
                  <ThumbsDown className="w-3 h-3" />
                </button>
                {feedbackSent && <span className="font-mono text-[9px] text-console-muted">Recorded</span>}
              </div>
            )}
          </div>
        </div>

        {/* SECTION B: ATT&CK Threat Mapping */}
        <div className="p-3 bg-console-header-bg border border-console-border rounded-md space-y-2">
          <div className="flex items-center gap-1.5 text-[10px] uppercase font-mono text-console-muted tracking-wider">
            <FileText className="w-3.5 h-3.5 text-console-muted" />
            <span>ATT&amp;CK Threat Mapping</span>
          </div>
          {technique ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 pt-0.5">
                <TechniqueChip id={technique.technique_id} name={technique.name} tactic={technique.tactic} />
                <span className="font-mono text-[10px] text-console-muted">
                  TACTIC: <span className="text-console-text uppercase font-semibold">{technique.tactic}</span>
                </span>
              </div>
              <p className="font-sans text-[11px] text-console-muted pt-1 leading-normal">
                <span className="text-console-text font-medium">Mitigation:</span> {technique.mitigation}
              </p>
            </>
          ) : (
            <p className="text-[11px] text-console-muted italic">No technique mapping available yet.</p>
          )}
        </div>

        {/* SECTION C: Evidence Selector & ShapBars */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ArrowRight className="w-4 h-4 text-console-accent" />
              <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider">Tabular Feature Evidence (Explanation Weights)</span>
            </div>

            <div className="flex items-center gap-1.5 p-0.5 bg-console-bg border border-console-border rounded">
              <button
                onClick={() => setMethod("shap")}
                className={`px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded transition-colors ${
                  method === "shap" ? "bg-console-accent-dim text-console-accent border border-console-accent/20" : "text-console-muted hover:text-console-text"
                }`}
              >
                SHAP
              </button>
              <button
                onClick={() => setMethod("lime")}
                className={`px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded transition-colors ${
                  method === "lime" ? "bg-console-accent-dim text-console-accent border border-console-accent/20" : "text-console-muted hover:text-console-text"
                }`}
              >
                LIME
              </button>
            </div>
          </div>

          <div className="p-3 bg-console-input-bg/60 border border-console-border rounded-md relative min-h-[120px]">
            {loadingEvidence && (
              <div className="absolute inset-0 flex items-center justify-center bg-console-input-bg/80 z-20">
                <div className="w-5 h-5 border-2 border-t-console-accent border-r-transparent animate-spin rounded-full"></div>
              </div>
            )}
            {evidenceError && <p className="text-xs text-console-critical font-mono">{evidenceError}</p>}
            {!evidenceError && <ShapBars features={evidenceFeatures} />}
          </div>
        </div>

        {/* SECTION D: Perturbation Testing Sandbox (E2 / PC, made visible) */}
        <div className="bg-console-header-bg/40 border border-console-border rounded-md p-4 space-y-4" id="perturbation-testing-tool">
          <div className="border-b border-console-border pb-2">
            <div className="flex items-center justify-between">
              <h4 className="font-display font-semibold text-xs uppercase tracking-wider flex items-center gap-1.5 text-console-warning">
                <Sliders className="w-4 h-4" />
                Explanation Stability Sandbox (Perturbation)
              </h4>
              {efm !== null && <EfmBadge score={efm} />}
            </div>
            <p className="font-sans text-[11px] text-console-muted mt-1">
              Select cited features to remove and re-run detection — flips the prediction only if they were genuinely load-bearing.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            <div className="md:col-span-5 space-y-3">
              <span className="font-mono text-[9px] text-console-muted uppercase tracking-wider block">Omit active inputs:</span>
              <div className="space-y-1.5 bg-console-input-bg p-2.5 border border-console-border rounded max-h-[130px] overflow-y-auto">
                {evidenceFeatures.map((f, idx) => {
                  const isOmitted = disabledFeatures.includes(f.feature);
                  return (
                    <label key={idx} className="flex items-center gap-2 cursor-pointer text-xs font-mono select-none">
                      <input
                        type="checkbox"
                        checked={isOmitted}
                        onChange={() => toggleFeatureDisable(f.feature)}
                        className="accent-console-accent w-3.5 h-3.5 border-console-border bg-console-input-bg"
                      />
                      <span className={isOmitted ? "text-console-muted line-through" : "text-console-text font-bold"}>
                        {f.feature} <span className="text-[10px] text-console-muted">({f.value})</span>
                      </span>
                    </label>
                  );
                })}
              </div>

              <button
                onClick={runPerturbationTest}
                disabled={disabledFeatures.length === 0 || perturbationResult?.running}
                className="w-full flex items-center justify-center gap-1.5 px-3 py-1.5 rounded bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent text-xs font-mono font-bold uppercase tracking-wider text-console-accent disabled:opacity-40 cursor-pointer"
              >
                <RefreshCcw className={`w-3.5 h-3.5 ${perturbationResult?.running ? "animate-spin" : ""}`} />
                <span>Test Explanation</span>
              </button>
            </div>

            <div className="md:col-span-7 bg-console-input-bg border border-console-border rounded p-3 flex flex-col justify-center min-h-[140px]">
              {!perturbationResult ? (
                <div className="text-center space-y-1.5 py-4">
                  <Info className="w-5 h-5 text-console-muted mx-auto" />
                  <p className="text-[11px] font-sans text-console-muted">
                    Check features to omit on the left, then click "Test Explanation" to run stability checks.
                  </p>
                </div>
              ) : perturbationResult.running ? (
                <div className="text-center space-y-2 py-4">
                  <div className="w-5 h-5 border-2 border-t-console-warning border-r-transparent animate-spin rounded-full mx-auto"></div>
                  <p className="text-[11px] font-mono text-console-muted">Recalculating prediction matrix...</p>
                </div>
              ) : (
                <div className="space-y-3 font-mono text-xs">
                  <div className="flex items-center justify-between border-b border-console-border pb-1.5">
                    <span className="text-[9px] text-console-muted uppercase">PERTURBED DECISION</span>
                    <span className={`font-bold uppercase ${perturbationResult.changed ? "text-console-positive" : "text-console-critical"}`}>
                      {perturbationResult.perturbed.predicted_class}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-[11px]">
                    <div className="bg-console-bg p-1.5 rounded border border-console-border">
                      <span className="text-[9px] text-console-muted block">ORIGINAL CONF</span>
                      <span className="font-bold">{(perturbationResult.original.confidence * 100).toFixed(0)}%</span>
                    </div>
                    <div className="bg-console-bg p-1.5 rounded border border-console-border">
                      <span className="text-[9px] text-console-muted block">PERTURBED CONF</span>
                      <span className="font-bold">{(perturbationResult.perturbed.confidence * 100).toFixed(0)}%</span>
                    </div>
                  </div>

                  <div
                    className={`p-2 rounded text-[10px] border ${
                      perturbationResult.changed ? "bg-green-500/10 border-console-positive/20 text-console-positive" : "bg-red-500/10 border-console-critical/20 text-console-critical"
                    }`}
                  >
                    <p className="font-sans leading-relaxed">
                      {perturbationResult.changed ? (
                        <span>
                          ✔ <strong>Prediction flipped!</strong> Removing the cited features flips the model's classification — validates explanation fidelity (C2).
                        </span>
                      ) : (
                        <span>
                          ✖ <strong>Prediction robust.</strong> Removing these features does not flip the decision.
                        </span>
                      )}
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* SECTION E: Related Spawned Mitigation Actions */}
        <div className="space-y-3" id="spawned-actions-section">
          <div className="flex items-center gap-2 text-[10px] uppercase font-mono text-console-muted tracking-wider">
            <Layers className="w-4 h-4 text-console-accent" />
            <span>Spawned Prevention Actions ({relatedActions.length})</span>
          </div>

          {relatedActions.length === 0 ? (
            <p className="text-xs text-console-muted italic">No mitigation actions currently staged for this alert.</p>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {relatedActions.map((act) => (
                <div
                  key={act.id}
                  onClick={() => onNavigate?.("Actions & Approvals", { actionId: act.id })}
                  className="bg-console-bg border border-console-border hover:border-console-accent rounded p-2.5 cursor-pointer transition-colors flex items-center justify-between group"
                >
                  <div className="space-y-1 truncate pr-2">
                    <span className="font-mono text-[10px] text-console-accent uppercase font-bold block">{act.action_type.replace(/_/g, " ")}</span>
                    <span className="font-mono text-[11px] text-console-text block truncate font-medium">{act.target}</span>
                  </div>
                  <div className="flex flex-col items-end shrink-0 gap-1">
                    <StatusTag status={act.status} />
                    <span className="font-mono text-[9px] text-console-muted group-hover:underline flex items-center gap-0.5">
                      Stage desk
                      <Zap className="w-2.5 h-2.5" />
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* SECTION F: Execution Metadata */}
        {justification && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1 text-[11px] border-t border-console-border font-mono text-console-muted">
            <div>
              <span className="font-sans text-console-muted block">TRIGGER POLICY</span>
              <span className="text-console-text font-bold uppercase">{justification.policy.rule_id ?? "none"}</span>
            </div>
            <div>
              <span className="font-sans text-console-muted block">AUTONOMY PROFILE</span>
              <span className="text-console-text font-bold uppercase">{justification.policy.autonomy}</span>
            </div>
            <div>
              <span className="font-sans text-console-muted block">ROLLBACK SAFETY</span>
              <span className="text-console-text font-bold uppercase flex items-center gap-1">
                <RefreshCcw className="w-3 h-3 text-console-positive" />
                {justification.rollback.reversible
                  ? `Reversible${justification.rollback.ttl_seconds ? ` for ${Math.round(justification.rollback.ttl_seconds / 60)}m` : ""}`
                  : "Irreversible"}
              </span>
            </div>
          </div>
        )}
      </div>

      {/* 5. Action Panel Footer */}
      {footerActions && <div className="px-4 py-3 bg-console-header-bg/60 border-t border-console-border flex flex-wrap items-center justify-end gap-2.5">{footerActions}</div>}
    </div>
  );
};
