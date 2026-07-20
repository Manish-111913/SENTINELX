/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Incident, IncidentDetail, Action, ThreatTechnique, severityBand } from "../../api";
import { DataTable, Column } from "../DataTable";
import { SeverityTag, StatusTag, TechniqueChip } from "../Tags";
import { EmptyState, ErrorState } from "../FeedbackStates";
import { ShieldCheck, Layers, ArrowRight, Shield, Activity, Clock, ExternalLink } from "lucide-react";

interface IncidentsProps {
  initialIncidentId?: string;
  onNavigate: (page: string, params?: any) => void;
}

export function Incidents({ initialIncidentId, onNavigate }: IncidentsProps) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [techniques, setTechniques] = useState<Record<string, ThreatTechnique>>({});
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [detailedIncident, setDetailedIncident] = useState<IncidentDetail | null>(null);
  const [relatedActions, setRelatedActions] = useState<Action[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadIncidents = async () => {
    setLoading(true);
    try {
      const [data, techniqueList] = await Promise.all([api.getIncidents(), api.getThreatTechniques()]);
      setIncidents(data);
      setTechniques(Object.fromEntries(techniqueList.map((t) => [t.technique_id, t])));
      setError(null);

      if (initialIncidentId) {
        setSelectedIncidentId(initialIncidentId);
      } else if (data.length > 0 && !selectedIncidentId) {
        setSelectedIncidentId(data[0].id);
      }
    } catch (e: any) {
      setError(e.message || "Couldn't load incidents.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialIncidentId]);

  useEffect(() => {
    if (!selectedIncidentId) {
      setDetailedIncident(null);
      setRelatedActions([]);
      return;
    }
    let cancelled = false;
    Promise.all([api.getIncident(selectedIncidentId), api.getActions({ incidentId: selectedIncidentId, limit: 100 })])
      .then(([detail, actionsPage]) => {
        if (!cancelled) {
          setDetailedIncident(detail);
          setRelatedActions(actionsPage.items);
        }
      })
      .catch((e) => console.error(e));
    return () => {
      cancelled = true;
    };
  }, [selectedIncidentId]);

  const techniqueName = (id: string) => techniques[id]?.name ?? id;

  const incidentColumns: Column<Incident>[] = [
    {
      key: "technique",
      label: "Technique",
      sortable: true,
      render: (item) => <TechniqueChip id={item.technique} name={techniqueName(item.technique)} />,
    },
    {
      key: "src_ip",
      label: "Source IP",
      sortable: true,
      render: (item) => <span className="font-mono text-console-text font-bold">{item.src_ip}</span>,
    },
    {
      key: "risk_score",
      label: "Agg Risk",
      sortable: true,
      render: (item) => (
        <span className={`font-mono font-black ${item.risk_score >= 0.85 ? "text-console-critical" : item.risk_score >= 0.7 ? "text-console-warning" : "text-console-muted"}`}>
          {Math.round(item.risk_score * 100)}%
        </span>
      ),
    },
    {
      key: "status",
      label: "State",
      sortable: true,
      render: (item) => <StatusTag status={item.status} />,
    },
  ];

  const orderedAlerts = detailedIncident
    ? [...detailedIncident.alerts].sort((a, b) => new Date(a.ts).getTime() - new Date(b.ts).getTime())
    : [];

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="incidents-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load incidents" message={error} onRetry={loadIncidents} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="incidents-view-main">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">Security Incident Clusters</h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Review automated alert correlation, impact vectors, and cluster remediation status
        </p>
      </div>

      {incidents.length === 0 ? (
        <EmptyState title="No Incidents Yet" description="Correlated incident clusters appear once related alerts from the same source/technique arrive within the correlation window." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div className="lg:col-span-5 bg-console-panel border border-[#253346] rounded-md h-[720px] flex flex-col overflow-hidden shadow-md" id="incidents-list-pane">
            <div className="p-3.5 bg-[#121a25] border-b border-[#253346]">
              <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
                <Layers className="w-4 h-4 text-[#F85149]" />
                Correlated Incident Dossiers
              </span>
            </div>
            <div className="grow overflow-hidden h-full">
              <DataTable
                columns={incidentColumns}
                data={incidents}
                searchKey="src_ip"
                searchPlaceholder="Filter by source IP..."
                onRowClick={(inc) => setSelectedIncidentId(inc.id)}
                selectedRowId={selectedIncidentId || undefined}
                itemsPerPage={10}
              />
            </div>
          </div>

          <div className="lg:col-span-7 space-y-6" id="incidents-detail-pane">
            {detailedIncident ? (
              <div className="space-y-6 bg-console-panel border border-[#253346] rounded-md p-5 shadow-lg relative overflow-hidden">
                <div className="absolute top-0 right-0 p-4 font-mono text-[9px] text-console-muted select-none uppercase tracking-widest bg-[#121a25] border-b border-l border-[#253346] rounded-bl-md">
                  {detailedIncident.id.slice(0, 8)}
                </div>

                <div className="space-y-3 pr-28 pb-4 border-b border-[#253346]">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusTag status={detailedIncident.status} />
                  </div>
                  <h2 className="font-display font-extrabold text-lg sm:text-xl text-console-text">
                    {techniqueName(detailedIncident.technique)} from {detailedIncident.src_ip}
                  </h2>
                  <p className="font-sans text-xs text-console-muted leading-relaxed">
                    {detailedIncident.alerts.length} correlated alert(s), window {new Date(detailedIncident.ts_start).toLocaleString()}
                    {detailedIncident.ts_end ? ` – ${new Date(detailedIncident.ts_end).toLocaleTimeString()}` : ""}.
                  </p>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 bg-[#0F1620] p-4 border border-[#253346] rounded-md">
                  <div className="space-y-1.5">
                    <span className="text-[9px] uppercase font-mono text-console-muted tracking-wider block">Aggregated Risk Score</span>
                    <div className="flex items-center gap-3">
                      <span className={`font-mono text-2xl font-black ${detailedIncident.risk_score >= 0.85 ? "text-console-critical" : detailedIncident.risk_score >= 0.7 ? "text-console-warning" : "text-console-muted"}`}>
                        {Math.round(detailedIncident.risk_score * 100)}%
                      </span>
                      <div className="flex-1 h-2 bg-[#1b2531] rounded overflow-hidden">
                        <div
                          className={`h-full rounded ${detailedIncident.risk_score >= 0.85 ? "bg-console-critical" : detailedIncident.risk_score >= 0.7 ? "bg-console-warning" : "bg-console-muted"}`}
                          style={{ width: `${Math.round(detailedIncident.risk_score * 100)}%` }}
                        ></div>
                      </div>
                    </div>
                  </div>

                  <div className="space-y-1.5 sm:border-l border-[#253346] sm:pl-4">
                    <span className="text-[9px] uppercase font-mono text-console-muted tracking-wider block">Primary Technique</span>
                    <TechniqueChip id={detailedIncident.technique} name={techniqueName(detailedIncident.technique)} tactic={techniques[detailedIncident.technique]?.tactic} />
                  </div>

                  <div className="space-y-1.5 sm:border-l border-[#253346] sm:pl-4">
                    <span className="text-[9px] uppercase font-mono text-console-muted tracking-wider block">Attack Source</span>
                    <span className="font-mono text-xs text-white font-bold block bg-[#162744]/60 border border-[#4C8DFF]/20 px-2 py-0.5 rounded w-max">{detailedIncident.src_ip}</span>
                  </div>
                </div>

                <div className="space-y-3">
                  <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block flex items-center gap-1.5">
                    <Activity className="w-4 h-4 text-[#F85149]" />
                    Correlated Threat Timeline
                  </span>

                  <div className="relative pl-6 border-l-2 border-[#253346] ml-3.5 space-y-5 py-2">
                    {orderedAlerts.map((alert) => (
                      <div key={alert.id} className="relative group">
                        <span className="absolute -left-[32px] top-1 w-3.5 h-3.5 rounded-full bg-[#0F1620] border-2 border-[#253346] flex items-center justify-center group-hover:border-[#4C8DFF] transition-all">
                          <span
                            className={`w-1.5 h-1.5 rounded-full ${
                              severityBand(alert.severity) === "Critical" ? "bg-console-critical" : severityBand(alert.severity) === "High" ? "bg-console-warning" : "bg-console-muted"
                            }`}
                          />
                        </span>

                        <div
                          onClick={() => onNavigate("Alerts", { alertId: alert.id })}
                          className="p-3 bg-[#0F1620] border border-[#253346] hover:border-[#4C8DFF] rounded transition-all cursor-pointer flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                        >
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <SeverityTag severity={severityBand(alert.severity).toLowerCase() as any} />
                              <span className="font-display font-extrabold text-xs text-console-text group-hover:text-[#4C8DFF] transition-colors">{alert.predicted_class}</span>
                            </div>
                            <div className="font-mono text-[10px] text-console-muted">
                              <span className="text-console-text font-bold">{alert.src_ip}</span> ➔ {alert.dst_ip}
                            </div>
                            <div className="flex items-center gap-1.5 text-[9px] text-console-muted font-mono uppercase mt-1">
                              <Clock className="w-3 h-3" />
                              {new Date(alert.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
                            </div>
                          </div>
                          <div className="p-1 rounded bg-[#131b26] border border-[#253346] text-console-muted group-hover:text-white transition-colors" title="Inspect Explanation">
                            <ExternalLink className="w-3.5 h-3.5" />
                          </div>
                        </div>
                      </div>
                    ))}
                    {orderedAlerts.length === 0 && <p className="font-sans text-xs text-console-muted">No correlated threat events registered.</p>}
                  </div>
                </div>

                <div className="space-y-3 pt-2">
                  <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-[#3FB950]" />
                    Remediation Responses Taken
                  </span>

                  <div className="space-y-2">
                    {relatedActions.map((act) => (
                      <div
                        key={act.id}
                        onClick={() => onNavigate("Actions & Approvals")}
                        className="p-3 bg-[#0F1620] hover:bg-[#121a25] border border-[#253346] hover:border-[#3FB950]/50 rounded cursor-pointer transition-colors flex items-center justify-between gap-3 group"
                      >
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="font-mono text-xs text-[#E6EDF3] font-bold uppercase">{act.action_type.replace(/_/g, " ")}</span>
                            <span className="px-1.5 py-0.2 rounded bg-[#131b26] border border-[#253346] font-mono text-[9px] text-console-muted uppercase">{act.justification_json.policy.autonomy}</span>
                          </div>
                          <div className="font-mono text-[10px] text-console-muted">
                            TARGET: <span className="text-[#E6EDF3]">{act.target}</span>
                          </div>
                        </div>
                        <div className="flex items-center gap-3">
                          <StatusTag status={act.status} />
                          <ArrowRight className="w-4 h-4 text-[#3FB950] opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                        </div>
                      </div>
                    ))}

                    {relatedActions.length === 0 && (
                      <div className="p-3.5 bg-[#0F1620] border border-[#253346] border-dashed rounded text-center">
                        <p className="font-sans text-xs text-console-muted">No remediation actions have been initiated for this incident cluster yet.</p>
                      </div>
                    )}
                  </div>
                </div>

                <div className="pt-4 border-t border-[#253346] flex flex-wrap justify-between items-center gap-3">
                  <button onClick={() => onNavigate("Actions & Approvals")} className="font-mono text-xs text-[#4C8DFF] hover:underline uppercase flex items-center gap-1.5 cursor-pointer">
                    <Shield className="w-4 h-4" />
                    <span>Staged Responses Workspace</span>
                  </button>
                </div>
              </div>
            ) : (
              <EmptyState title="No Incident Dossier Selected" description="Select an incident cluster dossier from the manager log on the left to review telemetry timeline, attack sources, and remediation actions." />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
