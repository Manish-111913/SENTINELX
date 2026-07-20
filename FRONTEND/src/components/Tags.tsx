/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React from "react";
import { AlertCircle, CheckCircle, HelpCircle, Shield, Sliders } from "lucide-react";

interface SeverityTagProps {
  severity: "low" | "medium" | "high" | "critical";
}

export function SeverityTag({ severity }: SeverityTagProps) {
  const styles = {
    low: "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900/50 text-emerald-700 dark:text-console-positive",
    medium: "bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-900/50 text-amber-700 dark:text-console-warning",
    high: "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-900/50 text-rose-700 dark:text-console-critical",
    critical: "bg-red-50 dark:bg-red-950/40 border-red-200 dark:border-red-900/60 text-red-700 dark:text-console-critical font-bold animate-pulse"
  };

  return (
    <span 
      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[10px] font-mono uppercase tracking-wider border ${styles[severity]}`}
      id={`severity-${severity}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${
        severity === "low" ? "bg-emerald-500 dark:bg-console-positive" : 
        severity === "medium" ? "bg-amber-500 dark:bg-console-warning" : 
        "bg-red-500 dark:bg-console-critical"
      }`}></span>
      {severity}
    </span>
  );
}

interface StatusTagProps {
  status: string;
}

export function StatusTag({ status }: StatusTagProps) {
  const formatted = status.replace("_", " ");
  
  let styles = "bg-slate-100 dark:bg-slate-800/50 border-slate-200 dark:border-slate-700 text-slate-700 dark:text-console-text";
  
  switch (status) {
    case "open":
    case "new":
    case "pending":
    case "suggested":
      styles = "bg-violet-50 dark:bg-violet-950/30 border-violet-200 dark:border-violet-900/50 text-violet-700 dark:text-violet-400";
      break;
    case "reviewed":
    case "contained":
    case "ack":
      styles = "bg-sky-50 dark:bg-sky-950/30 border-sky-200 dark:border-sky-900/50 text-sky-700 dark:text-sky-400";
      break;
    case "resolved":
    case "applied":
    case "approved":
    case "closed":
      styles = "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900/50 text-emerald-700 dark:text-console-positive";
      break;
    case "rejected":
    case "rolled_back":
      styles = "bg-rose-50 dark:bg-rose-950/30 border-rose-200 dark:border-rose-900/50 text-rose-700 dark:text-console-critical";
      break;
  }

  return (
    <span 
      className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-sans font-medium uppercase tracking-wider border ${styles}`}
      id={`status-tag-${status}`}
    >
      {formatted}
    </span>
  );
}

interface TechniqueChipProps {
  id: string;
  name: string;
  tactic?: string;
}

export function TechniqueChip({ id, name, tactic }: TechniqueChipProps) {
  return (
    <div 
      className="group relative inline-flex items-center gap-1 bg-console-bg hover:bg-console-accent-dim/30 border border-console-border hover:border-console-accent rounded px-2 py-0.5 text-xs font-mono text-console-text transition-colors cursor-help"
      title={`${id}: ${name} ${tactic ? `(${tactic})` : ""}`}
      id={`technique-chip-${id}`}
    >
      <Sliders className="w-3 h-3 text-console-muted" />
      <span className="text-console-accent font-semibold">{id}</span>
      <span className="text-console-muted">|</span>
      <span className="truncate max-w-[140px] text-console-text">{name}</span>
      
      {/* Absolute Mitre Tooltip on Hover */}
      <div className="absolute bottom-full left-0 mb-2 hidden group-hover:block z-50 w-64 bg-console-panel border border-console-border rounded-md p-3 shadow-xl pointer-events-none">
        <p className="font-sans text-[10px] uppercase font-bold text-console-muted tracking-wider">MITRE ATT&CK Technique</p>
        <p className="font-mono text-xs font-bold text-console-accent mt-1">{id}: {name}</p>
        {tactic && (
          <p className="font-sans text-xs text-console-text mt-1">
            <span className="text-console-muted">Tactic:</span> {tactic}
          </p>
        )}
        <div className="border-t border-console-border mt-2 pt-1.5">
          <p className="font-sans text-[11px] text-console-muted italic">SENTINELX auto-maps classifications back to standardized MITRE behaviors.</p>
        </div>
      </div>
    </div>
  );
}

interface EfmBadgeProps {
  score: number; // Explanation Fidelity Measure 0-1
  threshold?: number; // e.g. 0.80
}

// Default matches BACKEND/app/config.py's EFM_THRESHOLD (τ) default.
export function EfmBadge({ score, threshold = 0.6 }: EfmBadgeProps) {
  const isBelowThreshold = score < threshold;
  const scorePercent = Math.round(score * 100);

  return (
    <div 
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded border font-mono text-xs ${
        isBelowThreshold 
          ? "bg-amber-50 dark:bg-amber-950/30 border-amber-200 dark:border-amber-900/50 text-amber-700 dark:text-console-warning" 
          : "bg-emerald-50 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-900/50 text-emerald-700 dark:text-console-positive"
      }`}
      id={`efm-badge-${scorePercent}`}
      role="status"
    >
      <Shield className={`w-3.5 h-3.5 ${isBelowThreshold ? "text-amber-500 dark:text-console-warning" : "text-emerald-500 dark:text-console-positive"}`} />
      <span className="font-sans uppercase tracking-wider text-[10px] font-semibold">EFM Confidence</span>
      <span className="font-bold border-l border-current pl-1.5 font-mono">{score.toFixed(2)}</span>
      {isBelowThreshold && (
        <span className="text-[10px] font-sans px-1 rounded bg-amber-500 dark:bg-[#5a3915] text-white font-bold ml-1 animate-pulse">
          LOW
        </span>
      )}
    </div>
  );
}
