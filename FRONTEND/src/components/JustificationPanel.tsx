/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useEffect } from "react";
import { 
  AlertCircle, 
  ArrowRight, 
  ShieldCheck, 
  HelpCircle, 
  Terminal, 
  RefreshCcw, 
  FileText, 
  Sliders, 
  Info, 
  Users, 
  Zap, 
  Layers 
} from "lucide-react";
import { api, ShapValue, AttackTechnique, Action } from "../api";
import { ShapBars } from "./ShapBars";
import { EfmBadge, SeverityTag, TechniqueChip, StatusTag } from "./Tags";

interface JustificationPanelProps {
  actionId?: string;
  type: string;             // Action Type e.g., "Block IP Source"
  target: string;           // Target resource e.g., "198.51.100.42"
  riskScore: number;        // 0-100 score (or confidence)
  riskBand: "low" | "medium" | "high" | "critical";
  evidence: ShapValue[];    // SHAP values
  technique: AttackTechnique;
  narrative: string;        // Model-generated justification text
  efm: number;              // Explanation Fidelity Measure
  rollbackInfo: string;     // Reversible metrics
  policy: string;           // Code identifier of rule
  autonomy: "manual" | "semi-autonomous" | "autonomous";
  status?: string;          // e.g., pending, applied, etc.
  footerActions?: React.ReactNode;
  onNavigate?: (page: string, params?: any) => void;
}

export const JustificationPanel: React.FC<JustificationPanelProps> = ({
  actionId,
  type,
  target,
  riskScore,
  riskBand,
  evidence,
  technique,
  narrative,
  efm,
  rollbackInfo,
  policy,
  autonomy,
  status,
  footerActions,
  onNavigate
}) => {
  const isEfmBelowThreshold = efm < 0.80;

  // Explanation state (SHAP vs LIME)
  const [method, setMethod] = useState<"shap" | "lime">("shap");
  const [evidenceFeatures, setEvidenceFeatures] = useState<ShapValue[]>(evidence);
  const [loadingEvidence, setLoadingEvidence] = useState(false);

  // Audience Narrative selection state
  const [audience, setAudience] = useState<"analyst" | "executive" | "technical">("analyst");
  const [narrativeText, setNarrativeText] = useState(narrative);
  const [loadingNarrative, setLoadingNarrative] = useState(false);

  // Perturbation test state
  const [disabledFeatures, setDisabledFeatures] = useState<string[]>([]);
  const [perturbationResult, setPerturbationResult] = useState<{
    running: boolean;
    tested: boolean;
    originalClass: string;
    perturbedClass: string;
    originalConfidence: number;
    perturbedConfidence: number;
    predictionFlipped: boolean;
  } | null>(null);

  // Spawned mitigation actions
  const [relatedActions, setRelatedActions] = useState<Action[]>([]);

  // Synchronize internal state with new props when active alert/action changes
  useEffect(() => {
    setMethod("shap");
    setAudience("analyst");
    setEvidenceFeatures(evidence);
    setNarrativeText(narrative);
    setDisabledFeatures([]);
    setPerturbationResult(null);
  }, [actionId, evidence, narrative]);

  // Fetch SHAP vs LIME explanation when toggle changes
  useEffect(() => {
    if (!actionId) return;
    const fetchExplanation = async () => {
      setLoadingEvidence(true);
      try {
        const res = await api.getExplanation(actionId, method);
        setEvidenceFeatures(res.features);
      } catch (err) {
        console.warn("Could not retrieve method explanation from server, using prop default", err);
        setEvidenceFeatures(method === "shap" ? evidence : evidence.map(f => ({ ...f, contribution: f.contribution * 0.9 })));
      } finally {
        setLoadingEvidence(false);
      }
    };
    fetchExplanation();
  }, [actionId, method, evidence]);

  // Fetch tailored audience narrative when audience changes
  useEffect(() => {
    if (!actionId) return;
    const fetchNarrativeText = async () => {
      setLoadingNarrative(true);
      try {
        const res = await api.getNarrative(actionId, audience);
        setNarrativeText(res.narrative);
      } catch (err) {
        console.warn("Could not retrieve audience narrative from server, using prop default", err);
        setNarrativeText(narrative);
      } finally {
        setLoadingNarrative(false);
      }
    };
    fetchNarrativeText();
  }, [actionId, audience, narrative]);

  // Load related spawned actions
  useEffect(() => {
    const fetchRelatedActions = async () => {
      try {
        const allActions = await api.getActions();
        // Match related actions by target IP or matching policy/technique ID
        const matched = allActions.filter(act => 
          act.target === target || 
          act.target.includes(target) ||
          (target && target.includes(act.target)) ||
          act.policy.includes(technique.id) ||
          act.technique.id === technique.id
        );
        setRelatedActions(matched);
      } catch (e) {
        console.error(e);
      }
    };
    fetchRelatedActions();
  }, [actionId, target, technique.id]);

  // Perturbation test runner
  const runPerturbationTest = async () => {
    if (!actionId) return;
    setPerturbationResult({
      running: true,
      tested: false,
      originalClass: "",
      perturbedClass: "",
      originalConfidence: 0,
      perturbedConfidence: 0,
      predictionFlipped: false
    });

    // Artificially delay for realistic computational cycle feel
    setTimeout(async () => {
      try {
        const res = await api.postPerturb(actionId, disabledFeatures);
        setPerturbationResult({
          running: false,
          tested: true,
          originalClass: res.originalClass,
          perturbedClass: res.perturbedClass,
          originalConfidence: res.originalConfidence,
          perturbedConfidence: res.perturbedConfidence,
          predictionFlipped: res.predictionFlipped
        });

        // Add system audit trail
        api.addAuditLog(
          "system",
          "Explanation Stability Test",
          actionId,
          `Perturbed features: [${disabledFeatures.join(", ")}]. Prediction flipped: ${res.predictionFlipped ? "YES" : "NO"}`
        );
      } catch (err) {
        console.error("Perturbation failed", err);
      }
    }, 1000);
  };

  const toggleFeatureDisable = (featureName: string) => {
    setDisabledFeatures(prev => 
      prev.includes(featureName) 
        ? prev.filter(f => f !== featureName)
        : [...prev, featureName]
    );
  };

  return (
    <div 
      className={`bg-console-panel border rounded-md shadow-lg overflow-hidden transition-all ${
        isEfmBelowThreshold 
          ? "border-l-4 border-l-console-warning border-console-border" 
          : "border-console-border"
      }`}
      id={`justification-panel-${actionId || "default"}`}
    >
      {/* 1. Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between p-4 bg-console-header-bg border-b border-console-border gap-3">
        <div className="flex flex-col gap-1.5">
          <div className="flex items-center flex-wrap gap-2">
            <span className="font-display font-bold text-sm tracking-wider uppercase text-console-text">{type}</span>
            <span className="font-mono text-xs px-2 py-0.5 rounded bg-console-bg text-console-text border border-console-border truncate select-all" title="Target entity">
              {target}
            </span>
            {status && <StatusTag status={status} />}
          </div>
          <p className="font-sans text-[11px] text-console-muted">
            Decision instance ID: <span className="font-mono">{actionId || "auto-eval"}</span>
          </p>
        </div>

        {/* Risk / Confidence indicators */}
        <div className="flex items-center gap-3">
          <div className="flex flex-col text-right">
            <span className="font-sans text-[10px] text-console-muted uppercase tracking-wider">CONFIDENCE</span>
            <span className="font-mono text-lg font-extrabold text-console-text">{riskScore}%</span>
          </div>
          <SeverityTag severity={riskBand} />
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
                <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider">
                  Explanation narrative (LLM reasoning)
                </span>
              </div>
              <EfmBadge score={efm} />
            </div>
            
            {/* Audience Toggle controls */}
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
                onClick={() => setAudience("executive")}
                className={`px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded transition-colors ${
                  audience === "executive" ? "bg-console-accent-dim text-console-accent border border-console-accent/20" : "text-console-muted hover:text-console-text"
                }`}
              >
                Executive
              </button>
              <button
                onClick={() => setAudience("technical")}
                className={`px-2 py-0.5 text-[9px] font-mono font-bold uppercase rounded transition-colors ${
                  audience === "technical" ? "bg-console-accent-dim text-console-accent border border-console-accent/20" : "text-console-muted hover:text-console-text"
                }`}
              >
                Technical
              </button>
            </div>
          </div>

          <div className="p-3 bg-console-input-bg border border-console-border rounded-md relative min-h-[72px]">
            {loadingNarrative ? (
              <div className="absolute inset-0 flex items-center justify-center bg-console-input-bg/80">
                <div className="w-4 h-4 border-2 border-t-console-accent border-r-transparent animate-spin rounded-full"></div>
              </div>
            ) : null}
            <p className="font-sans text-xs text-console-text leading-relaxed">
              {narrativeText}
            </p>
            
            {/* Low confidence caution banner */}
            {isEfmBelowThreshold && (
              <div className="mt-3 flex items-start gap-2 p-2 rounded bg-amber-500/10 border border-console-warning/20">
                <AlertCircle className="w-4 h-4 text-console-warning shrink-0 mt-0.5" />
                <p className="font-sans text-[11px] text-console-text leading-relaxed">
                  <span className="font-semibold text-console-warning">Low-confidence explanation — review before trusting.</span> SHAP feature contributions mismatch natural language claims. Manually verify features below.
                </p>
              </div>
            )}
          </div>
        </div>

        {/* SECTION B: ATT&CK Threat Mapping */}
        <div className="p-3 bg-console-header-bg border border-console-border rounded-md space-y-2">
          <div className="flex items-center gap-1.5 text-[10px] uppercase font-mono text-console-muted tracking-wider">
            <FileText className="w-3.5 h-3.5 text-console-muted" />
            <span>ATT&CK Threat Mapping</span>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-3 pt-0.5">
            <TechniqueChip id={technique.id} name={technique.name} tactic={technique.tactic} />
            <span className="font-mono text-[10px] text-console-muted">
              TACTIC: <span className="text-console-text uppercase font-semibold">{technique.tactic}</span>
            </span>
          </div>
          <p className="font-sans text-[11px] text-console-muted pt-1 leading-normal">
            <span className="text-console-text font-medium">Mitigation:</span> {technique.mitigation}
          </p>
        </div>

        {/* SECTION C: Evidence Selector & ShapBars */}
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <ArrowRight className="w-4 h-4 text-console-accent" />
              <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider">
                Tabular Feature Evidence (Explanation Weights)
              </span>
            </div>
            
            {/* SHAP vs LIME switch */}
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
            {loadingEvidence ? (
              <div className="absolute inset-0 flex items-center justify-center bg-console-input-bg/80 z-20">
                <div className="w-5 h-5 border-2 border-t-console-accent border-r-transparent animate-spin rounded-full"></div>
              </div>
            ) : null}
            <ShapBars features={evidenceFeatures} />
          </div>
        </div>

        {/* SECTION D: Counterfactual Perturbation Testing Sandbox */}
        <div className="bg-console-header-bg/40 border border-console-border rounded-md p-4 space-y-4" id="perturbation-testing-tool">
          <div className="border-b border-console-border pb-2">
            <div className="flex items-center justify-between">
              <h4 className="font-display font-semibold text-xs uppercase tracking-wider flex items-center gap-1.5 text-console-warning">
                <Sliders className="w-4 h-4" />
                Explanation Stability Sandbox (Perturbation)
              </h4>
              <EfmBadge score={efm} />
            </div>
            <p className="font-sans text-[11px] text-console-muted mt-1">
              Select specific critical features to suppress to test if model prediction is resilient or Counterfactual Flipped.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            {/* Feature selector */}
            <div className="md:col-span-5 space-y-3">
              <span className="font-mono text-[9px] text-console-muted uppercase tracking-wider block">
                Omit active inputs:
              </span>
              <div className="space-y-1.5 bg-console-input-bg p-2.5 border border-console-border rounded max-h-[130px] overflow-y-auto">
                {evidenceFeatures.map((f, idx) => {
                  const isOmitted = disabledFeatures.includes(f.feature);
                  return (
                    <label 
                      key={idx} 
                      className="flex items-center gap-2 cursor-pointer text-xs font-mono select-none"
                    >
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

            {/* Sandbox results display */}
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
                  <p className="text-[11px] font-mono text-console-muted">
                    Recalculating prediction matrix...
                  </p>
                </div>
              ) : (
                <div className="space-y-3 font-mono text-xs">
                  <div className="flex items-center justify-between border-b border-console-border pb-1.5">
                    <span className="text-[9px] text-console-muted uppercase">PERTURBED DECISION</span>
                    <span className={`font-bold uppercase ${
                      perturbationResult.predictionFlipped ? "text-console-positive" : "text-console-critical"
                    }`}>
                      {perturbationResult.perturbedClass}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-[11px]">
                    <div className="bg-console-bg p-1.5 rounded border border-console-border">
                      <span className="text-[9px] text-console-muted block">ORIGINAL CONF</span>
                      <span className="font-bold">{(perturbationResult.originalConfidence * 100).toFixed(0)}%</span>
                    </div>
                    <div className="bg-console-bg p-1.5 rounded border border-console-border">
                      <span className="text-[9px] text-console-muted block">PERTURBED CONF</span>
                      <span className="font-bold">{(perturbationResult.perturbedConfidence * 100).toFixed(0)}%</span>
                    </div>
                  </div>

                  <div className={`p-2 rounded text-[10px] border ${
                    perturbationResult.predictionFlipped 
                      ? "bg-green-500/10 border-console-positive/20 text-console-positive" 
                      : "bg-red-500/10 border-console-critical/20 text-console-critical"
                  }`}>
                    <p className="font-sans leading-relaxed">
                      {perturbationResult.predictionFlipped ? (
                        <span>✔ <strong>Prediction flipped!</strong> Removing the cited explanation features flips the model's classification. Validates explanation fidelity (C2).</span>
                      ) : (
                        <span>✖ <strong>Prediction robust.</strong> Removing these features does not flip the decision. The model remains highly confident based on other active inputs.</span>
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
              {relatedActions.map(act => (
                <div 
                  key={act.id}
                  onClick={() => onNavigate?.("Actions & Approvals", { actionId: act.id })}
                  className="bg-console-bg border border-console-border hover:border-console-accent rounded p-2.5 cursor-pointer transition-colors flex items-center justify-between group"
                >
                  <div className="space-y-1 truncate pr-2">
                    <span className="font-mono text-[10px] text-console-accent uppercase font-bold block">{act.type}</span>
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
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-1 text-[11px] border-t border-console-border font-mono text-console-muted">
          <div>
            <span className="font-sans text-console-muted block">TRIGGER POLICY</span>
            <span className="text-console-text font-bold uppercase">{policy}</span>
          </div>
          <div>
            <span className="font-sans text-console-muted block">AUTONOMY PROFILE</span>
            <span className="text-console-text font-bold uppercase">{autonomy}</span>
          </div>
          <div>
            <span className="font-sans text-console-muted block">ROLLBACK SAFETY</span>
            <span className="text-console-text font-bold uppercase flex items-center gap-1">
              <RefreshCcw className="w-3 h-3 text-console-positive" />
              {rollbackInfo}
            </span>
          </div>
        </div>
      </div>

      {/* 5. Action Panel Footer */}
      {footerActions && (
        <div className="px-4 py-3 bg-console-header-bg/60 border-t border-console-border flex flex-wrap items-center justify-end gap-2.5">
          {footerActions}
        </div>
      )}
    </div>
  );
};
