/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Policy, Autonomy, ATTACK_CLASSES, ACTION_TYPES } from "../../api";
import { DataTable, Column } from "../DataTable";
import { EmptyState, ErrorState } from "../FeedbackStates";
import { Sliders, Plus, Edit2, FileText } from "lucide-react";

export function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showForm, setShowForm] = useState(false);
  const [formId, setFormId] = useState<string | null>(null);
  const [formName, setFormName] = useState("");
  const [formClass, setFormClass] = useState<string>(ATTACK_CLASSES[0]);
  const [formMinRisk, setFormMinRisk] = useState(0.8);
  const [formActionType, setFormActionType] = useState<string>(ACTION_TYPES[0]);
  const [formAutonomy, setFormAutonomy] = useState<Autonomy>("approval_required");
  const [formReversible, setFormReversible] = useState(true);
  const [formEnabled, setFormEnabled] = useState(true);
  const [saveError, setSaveError] = useState<string | null>(null);

  const loadPolicies = async () => {
    setLoading(true);
    try {
      setPolicies(await api.getPolicies());
      setError(null);
    } catch (e: any) {
      setError(e.message || "Couldn't load policies.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPolicies();
  }, []);

  const handleEdit = (policy: Policy) => {
    setFormId(policy.id);
    setFormName(policy.name);
    setFormClass(policy.match_class);
    setFormMinRisk(policy.min_risk);
    setFormActionType(policy.action_type);
    setFormAutonomy(policy.autonomy);
    setFormReversible(policy.reversible);
    setFormEnabled(policy.enabled);
    setShowForm(true);
  };

  const resetForm = () => {
    setFormId(null);
    setFormName("");
    setFormClass(ATTACK_CLASSES[0]);
    setFormMinRisk(0.8);
    setFormActionType(ACTION_TYPES[0]);
    setFormAutonomy("approval_required");
    setFormReversible(true);
    setFormEnabled(true);
    setSaveError(null);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      name: formName || `${formClass}-${formActionType}`,
      match_class: formClass,
      min_risk: formMinRisk,
      action_type: formActionType,
      autonomy: formAutonomy,
      reversible: formReversible,
      enabled: formEnabled,
    };
    try {
      let result: Policy;
      if (formId) {
        result = await api.updatePolicy(formId, payload);
        setPolicies((prev) => prev.map((p) => (p.id === formId ? result : p)));
      } else {
        result = await api.createPolicy(payload);
        setPolicies((prev) => [result, ...prev]);
      }
      setShowForm(false);
      resetForm();
    } catch (err: any) {
      setSaveError(err.message || "Couldn't save policy.");
    }
  };

  const handleToggleEnable = async (policy: Policy) => {
    try {
      const result = await api.updatePolicy(policy.id, { ...policy, enabled: !policy.enabled });
      setPolicies((prev) => prev.map((p) => (p.id === policy.id ? result : p)));
    } catch (e) {
      console.error(e);
    }
  };

  const columns: Column<Policy>[] = [
    {
      key: "name",
      label: "Rule Name",
      sortable: true,
      render: (item) => <span className="font-mono text-console-accent font-semibold">{item.name}</span>,
    },
    {
      key: "match_class",
      label: "Attack Class",
      sortable: true,
      render: (item) => <span className="font-sans font-bold text-console-text">{item.match_class}</span>,
    },
    {
      key: "min_risk",
      label: "Min Risk",
      sortable: true,
      render: (item) => <span className="font-mono text-console-critical font-bold">{Math.round(item.min_risk * 100)}%</span>,
    },
    {
      key: "action_type",
      label: "Action Type",
      sortable: true,
      render: (item) => <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-console-bg text-console-text font-bold border border-console-border">{item.action_type.replace(/_/g, " ")}</span>,
    },
    {
      key: "autonomy",
      label: "Autonomy",
      sortable: true,
      render: (item) => <span className="text-console-text text-xs font-semibold uppercase">{item.autonomy.replace(/_/g, " ")}</span>,
    },
    {
      key: "reversible",
      label: "Reversible",
      sortable: true,
      render: (item) => (item.reversible ? <span className="font-mono text-[10px] text-console-positive font-bold uppercase">✔ YES</span> : <span className="font-mono text-[10px] text-console-critical font-bold uppercase">✖ NO</span>),
    },
    {
      key: "enabled",
      label: "Enabled",
      sortable: true,
      render: (item) => (
        <button
          onClick={() => handleToggleEnable(item)}
          className={`px-2 py-0.5 rounded font-mono text-[9px] font-bold uppercase transition-colors border cursor-pointer ${
            item.enabled ? "bg-green-500/10 border-green-500/30 text-green-500 hover:bg-green-500/20" : "bg-red-500/10 border-red-500/30 text-red-500 hover:bg-red-500/20"
          }`}
          title="Toggle rule status"
        >
          {item.enabled ? "ACTIVE" : "DISABLED"}
        </button>
      ),
    },
    {
      key: "actions",
      label: "Configure",
      render: (item) => (
        <button onClick={() => handleEdit(item)} className="p-1 rounded bg-console-bg hover:bg-console-border border border-console-border text-console-muted hover:text-console-text transition-colors cursor-pointer" title="Edit rule">
          <Edit2 className="w-3.5 h-3.5" />
        </button>
      ),
    },
  ];

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="policies-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load policies" message={error} onRetry={loadPolicies} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="policies-view-main">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">Active Mitigation Policies</h1>
          <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
            Define autonomy thresholds, dispatch conditions, and reversal protocols for the defensive execution loop
          </p>
        </div>
        {!showForm && (
          <button
            onClick={() => {
              resetForm();
              setShowForm(true);
            }}
            className="flex items-center gap-1 px-4 py-2 bg-console-accent hover:bg-console-accent/90 border border-console-accent text-white rounded font-mono text-xs font-bold uppercase tracking-wider transition-colors cursor-pointer"
          >
            <Plus className="w-4 h-4" />
            <span>Create Rule</span>
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {showForm && (
          <div className="lg:col-span-4 bg-console-panel border border-console-border rounded-md overflow-hidden shadow-lg" id="policies-form-pane">
            <div className="flex items-center justify-between p-4 bg-console-header-bg border-b border-console-border">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Sliders className="w-4 h-4 text-console-accent" />
                {formId ? "Modify Policy Rule" : "Create Policy Rule"}
              </span>
              <button
                onClick={() => {
                  setShowForm(false);
                  resetForm();
                }}
                className="text-console-muted hover:text-console-text"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSave} className="p-5 space-y-4">
              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Rule Name</label>
                <input
                  type="text"
                  required
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  placeholder="e.g. DoS flood -> block IP"
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                />
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Threat Classification Class</label>
                <select value={formClass} onChange={(e) => setFormClass(e.target.value)} className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent">
                  {ATTACK_CLASSES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Risk Activation Threshold ({Math.round(formMinRisk * 100)}%)</label>
                <input type="range" min="0" max="1" step="0.01" value={formMinRisk} onChange={(e) => setFormMinRisk(Number(e.target.value))} className="w-full accent-console-accent bg-console-input-bg h-1.5 rounded-lg appearance-none cursor-pointer" />
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Remediation Action Type</label>
                <select value={formActionType} onChange={(e) => setFormActionType(e.target.value)} className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent">
                  {ACTION_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t.replace(/_/g, " ")}
                    </option>
                  ))}
                </select>
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">Autonomy Profile</label>
                <select value={formAutonomy} onChange={(e) => setFormAutonomy(e.target.value as Autonomy)} className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent">
                  <option value="suggest">Suggest (recommendation only)</option>
                  <option value="approval_required">Approval Required (stages, awaits click)</option>
                  <option value="autonomous">Autonomous (executes once EFM confirms it)</option>
                </select>
              </div>

              <div className="flex gap-4 pt-1.5 font-mono text-xs">
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input type="checkbox" checked={formReversible} onChange={(e) => setFormReversible(e.target.checked)} className="accent-console-accent w-3.5 h-3.5 bg-console-input-bg border-console-border focus:ring-0" />
                  <span>Rollbackable</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input type="checkbox" checked={formEnabled} onChange={(e) => setFormEnabled(e.target.checked)} className="accent-console-positive w-3.5 h-3.5 bg-console-input-bg border-console-border focus:ring-0" />
                  <span>Active Rule</span>
                </label>
              </div>

              <div className="p-3 bg-console-bg border border-console-border rounded text-[11px] font-sans text-console-muted space-y-1.5">
                <span className="font-bold uppercase text-[9px] text-console-accent tracking-wider block">Rule Output Preview</span>
                <p className="leading-relaxed">
                  When <span className="text-console-accent font-semibold">{formClass}</span> with risk &ge; <span className="text-console-critical font-bold">{Math.round(formMinRisk * 100)}%</span>, trigger{" "}
                  <span className="text-console-text font-bold">{formActionType.replace(/_/g, " ")}</span>, requiring <span className="text-console-text font-semibold">{formAutonomy.replace(/_/g, " ")}</span>.
                </p>
              </div>

              {saveError && <p className="text-xs text-console-critical font-mono">{saveError}</p>}

              <div className="flex justify-end gap-2 pt-2 border-t border-console-border/60">
                <button
                  type="button"
                  onClick={() => {
                    setShowForm(false);
                    resetForm();
                  }}
                  className="px-3 py-1.5 rounded bg-console-bg border border-console-border text-xs font-mono font-bold uppercase text-console-muted hover:text-console-text transition-colors"
                >
                  Cancel
                </button>
                <button type="submit" className="px-3 py-1.5 rounded bg-console-accent hover:bg-console-accent/90 border border-console-accent text-white text-xs font-mono font-bold uppercase transition-colors">
                  Save Policy
                </button>
              </div>
            </form>
          </div>
        )}

        <div className={`bg-console-panel border border-console-border rounded-md overflow-hidden shadow-md h-[580px] flex flex-col ${showForm ? "lg:col-span-8" : "lg:col-span-12"}`} id="policies-table-pane">
          <div className="p-3.5 bg-console-header-bg border-b border-console-border flex justify-between items-center">
            <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
              <FileText className="w-4 h-4 text-console-accent" />
              Policy Execution Matrix
            </span>
          </div>

          <div className="grow overflow-hidden h-full">
            {policies.length === 0 ? (
              <EmptyState title="No Policies Configured" description="No active response conditions found. Create a rule to configure the automated mitigation loops." />
            ) : (
              <DataTable columns={columns} data={policies} searchKey="match_class" searchPlaceholder="Filter policies by threat class..." itemsPerPage={10} />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
