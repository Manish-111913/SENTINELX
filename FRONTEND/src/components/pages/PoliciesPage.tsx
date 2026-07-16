/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Policy } from "../../api";
import { DataTable, Column } from "../DataTable";
import { EmptyState } from "../FeedbackStates";
import { Sliders, Plus, Edit2, Trash, Check, Shield, FileText, Info } from "lucide-react";

export function PoliciesPage() {
  const [policies, setPolicies] = useState<Policy[]>([]);
  const [loading, setLoading] = useState(true);

  // Form State
  const [showForm, setShowForm] = useState(false);
  const [formId, setFormId] = useState<string | null>(null);
  const [formClass, setFormClass] = useState("Direct Reflection DDoS");
  const [formMinRisk, setFormMinRisk] = useState(80);
  const [formAction, setFormAction] = useState("IP Block");
  const [formAutonomy, setFormAutonomy] = useState<"manual" | "semi-autonomous" | "autonomous">("semi-autonomous");
  const [formReversible, setFormReversible] = useState(true);
  const [formEnabled, setFormEnabled] = useState(true);

  const loadPolicies = async () => {
    try {
      const data = await api.getPolicies();
      setPolicies(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPolicies();
  }, []);

  const handleEdit = (policy: Policy) => {
    setFormId(policy.id);
    setFormClass(policy.class);
    setFormMinRisk(policy.minRisk);
    setFormAction(policy.action);
    setFormAutonomy(policy.autonomy);
    setFormReversible(policy.reversible);
    setFormEnabled(policy.enabled);
    setShowForm(true);
  };

  const handleDelete = async (id: string) => {
    if (confirm("Are you sure you want to delete this policy?")) {
      try {
        await api.deletePolicy(id);
        setPolicies(prev => prev.filter(p => p.id !== id));
      } catch (e) {
        console.error(e);
      }
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const targetId = formId || `pol-${Math.floor(Math.random() * 900) + 10}`;
    const newPolicy: Policy = {
      id: targetId,
      class: formClass,
      minRisk: Number(formMinRisk),
      action: formAction,
      autonomy: formAutonomy,
      reversible: formReversible,
      enabled: formEnabled
    };

    try {
      let result: Policy;
      if (formId) {
        result = await api.updatePolicy(formId, newPolicy);
        setPolicies(prev => prev.map(p => p.id === formId ? result : p));
      } else {
        result = await api.createPolicy(newPolicy);
        setPolicies(prev => [result, ...prev]);
      }
      setShowForm(false);
      resetForm();
    } catch (e) {
      console.error(e);
    }
  };

  const handleToggleEnable = async (policy: Policy) => {
    const updated = { ...policy, enabled: !policy.enabled };
    try {
      const result = await api.updatePolicy(policy.id, updated);
      setPolicies(prev => prev.map(p => p.id === policy.id ? result : p));
    } catch (e) {
      console.error(e);
    }
  };

  const resetForm = () => {
    setFormId(null);
    setFormClass("Direct Reflection DDoS");
    setFormMinRisk(80);
    setFormAction("IP Block");
    setFormAutonomy("semi-autonomous");
    setFormReversible(true);
    setFormEnabled(true);
  };

  const columns: Column<Policy>[] = [
    {
      key: "id",
      label: "Rule ID",
      sortable: true,
      render: (item) => <span className="font-mono text-console-accent font-semibold">{item.id}</span>
    },
    {
      key: "class",
      label: "Attack Class",
      sortable: true,
      render: (item) => <span className="font-sans font-bold text-console-text">{item.class}</span>
    },
    {
      key: "minRisk",
      label: "Min Risk",
      sortable: true,
      render: (item) => <span className="font-mono text-console-critical font-bold">{item.minRisk}%</span>
    },
    {
      key: "action",
      label: "Action Type",
      sortable: true,
      render: (item) => <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-console-bg text-console-text font-bold border border-console-border">{item.action}</span>
    },
    {
      key: "autonomy",
      label: "Autonomy",
      sortable: true,
      render: (item) => <span className="text-console-text text-xs font-semibold uppercase">{item.autonomy}</span>
    },
    {
      key: "reversible",
      label: "Reversible",
      sortable: true,
      render: (item) => (
        item.reversible ? (
          <span className="font-mono text-[10px] text-console-positive font-bold uppercase">✔ YES</span>
        ) : (
          <span className="font-mono text-[10px] text-console-critical font-bold uppercase">✖ NO</span>
        )
      )
    },
    {
      key: "enabled",
      label: "Enabled",
      sortable: true,
      render: (item) => (
        <button
          onClick={() => handleToggleEnable(item)}
          className={`px-2 py-0.5 rounded font-mono text-[9px] font-bold uppercase transition-colors border cursor-pointer ${
            item.enabled 
              ? "bg-green-500/10 border-green-500/30 text-green-500 hover:bg-green-500/20" 
              : "bg-red-500/10 border-red-500/30 text-red-500 hover:bg-red-500/20"
          }`}
          title="Toggle rule status"
        >
          {item.enabled ? "ACTIVE" : "DISABLED"}
        </button>
      )
    },
    {
      key: "actions",
      label: "Configure",
      render: (item) => (
        <div className="flex items-center gap-1.5">
          <button
            onClick={() => handleEdit(item)}
            className="p-1 rounded bg-console-bg hover:bg-console-border border border-console-border text-console-muted hover:text-console-text transition-colors cursor-pointer"
            title="Edit rule"
          >
            <Edit2 className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => handleDelete(item.id)}
            className="p-1 rounded bg-console-bg hover:bg-red-500/10 border border-console-border text-console-muted hover:text-console-critical transition-colors cursor-pointer"
            title="Delete rule"
          >
            <Trash className="w-3.5 h-3.5" />
          </button>
        </div>
      )
    }
  ];

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="policies-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="policies-view-main">
      {/* Page Title */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
            Active Mitigation Policies
          </h1>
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
        
        {/* Form panel (Grid col span 4 if visible) */}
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
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Threat Classification Class
                </label>
                <select
                  value={formClass}
                  onChange={e => setFormClass(e.target.value)}
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                >
                  <option value="Direct Reflection DDoS">Direct Reflection DDoS</option>
                  <option value="SQL Injection Exploit">SQL Injection Exploit</option>
                  <option value="Data Exfiltration over DNS">Data Exfiltration over DNS</option>
                  <option value="Lateral Movement Attempt">Lateral Movement Attempt</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Aggregate Risk Activation Threshold ({formMinRisk}%)
                </label>
                <input
                  type="range"
                  min="1"
                  max="100"
                  value={formMinRisk}
                  onChange={e => setFormMinRisk(Number(e.target.value))}
                  className="w-full accent-console-accent bg-console-input-bg h-1.5 rounded-lg appearance-none cursor-pointer"
                />
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Remediation Action Type
                </label>
                <select
                  value={formAction}
                  onChange={e => setFormAction(e.target.value)}
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                >
                  <option value="IP Block">IP Block</option>
                  <option value="Process Termination">Process Termination</option>
                  <option value="Credential Revocation">Credential Revocation</option>
                  <option value="Isolate Endpoint">Isolate Endpoint</option>
                  <option value="WAF Filter Insertion">WAF Filter Insertion</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="block font-mono text-[10px] text-console-muted uppercase tracking-wider font-bold">
                  Autonomy Profile
                </label>
                <select
                  value={formAutonomy}
                  onChange={e => setFormAutonomy(e.target.value as any)}
                  className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs text-console-text focus:outline-none focus:ring-1 focus:ring-console-accent"
                >
                  <option value="manual">Manual (Operator must click dispatch)</option>
                  <option value="semi-autonomous">Semi-Autonomous (Auto-stages, awaits click)</option>
                  <option value="autonomous">Autonomous (Executes instantly, allows rollback)</option>
                </select>
              </div>

              <div className="flex gap-4 pt-1.5 font-mono text-xs">
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={formReversible}
                    onChange={e => setFormReversible(e.target.checked)}
                    className="accent-console-accent w-3.5 h-3.5 bg-console-input-bg border-console-border focus:ring-0"
                  />
                  <span>Rollbackable</span>
                </label>

                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={formEnabled}
                    onChange={e => setFormEnabled(e.target.checked)}
                    className="accent-console-positive w-3.5 h-3.5 bg-console-input-bg border-console-border focus:ring-0"
                  />
                  <span>Active Rule</span>
                </label>
              </div>

              {/* Dynamic preview block */}
              <div className="p-3 bg-console-bg border border-console-border rounded text-[11px] font-sans text-console-muted space-y-1.5">
                <span className="font-bold uppercase text-[9px] text-console-accent tracking-wider block">Rule Output Preview</span>
                <p className="leading-relaxed">
                  When <span className="text-console-accent font-semibold">{formClass}</span> with risk &ge; <span className="text-console-critical font-bold">{formMinRisk}%</span>, trigger <span className="text-console-text font-bold">{formAction}</span>, requiring <span className="text-console-text font-semibold">{formAutonomy}</span> authorization.
                </p>
              </div>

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
                <button
                  type="submit"
                  className="px-3 py-1.5 rounded bg-console-accent hover:bg-console-accent/90 border border-console-accent text-white text-xs font-mono font-bold uppercase transition-colors"
                >
                  Save Policy
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Policies table layout */}
        <div className={`bg-console-panel border border-console-border rounded-md overflow-hidden shadow-md h-[580px] flex flex-col ${
          showForm ? "lg:col-span-8" : "lg:col-span-12"
        }`} id="policies-table-pane">
          <div className="p-3.5 bg-console-header-bg border-b border-console-border flex justify-between items-center">
            <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
              <FileText className="w-4 h-4 text-console-accent" />
              Policy Execution Matrix
            </span>
          </div>

          <div className="grow overflow-hidden h-full">
            {policies.length === 0 ? (
              <EmptyState
                title="Policy Engines Deconfigured"
                description="No active response conditions found. Trigger policy creation to configure the automated MITRE mitigation loops."
              />
            ) : (
              <DataTable
                columns={columns}
                data={policies}
                searchKey="class"
                searchPlaceholder="Filter policies by threat class..."
                itemsPerPage={10}
              />
            )}
          </div>
        </div>

      </div>
    </div>
  );
}
