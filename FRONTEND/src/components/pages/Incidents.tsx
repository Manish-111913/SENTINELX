/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Incident, Alert, Action } from "../../api";
import { DataTable, Column } from "../DataTable";
import { SeverityTag, StatusTag, TechniqueChip } from "../Tags";
import { EmptyState } from "../FeedbackStates";
import { 
  AlertCircle, 
  Calendar, 
  ShieldCheck, 
  Terminal, 
  Layers, 
  ArrowRight, 
  Shield, 
  Activity, 
  Clock, 
  User, 
  ExternalLink,
  Zap,
  Info
} from "lucide-react";

interface IncidentsProps {
  initialIncidentId?: string;
  onNavigate: (page: string, params?: any) => void;
}

export function Incidents({ initialIncidentId, onNavigate }: IncidentsProps) {
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [selectedIncidentId, setSelectedIncidentId] = useState<string | null>(null);
  const [detailedIncident, setDetailedIncident] = useState<Incident | null>(null);
  const [actions, setActions] = useState<Action[]>([]);
  const [loading, setLoading] = useState(true);

  const loadIncidents = async () => {
    try {
      const data = await api.getIncidents();
      setIncidents(data);
      
      const actionsData = await api.getActions();
      setActions(actionsData);
      
      if (initialIncidentId) {
        setSelectedIncidentId(initialIncidentId);
      } else if (data.length > 0 && !selectedIncidentId) {
        setSelectedIncidentId(data[0].id);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadIncidents();
  }, [initialIncidentId]);

  useEffect(() => {
    const fetchIncidentDetail = async () => {
      if (!selectedIncidentId) {
        setDetailedIncident(null);
        return;
      }
      try {
        const detail = await api.getIncident(selectedIncidentId);
        if (detail) {
          setDetailedIncident(detail);
        }
      } catch (e) {
        console.error(e);
      }
    };
    fetchIncidentDetail();
  }, [selectedIncidentId]);

  const handleIncidentClick = (inc: Incident) => {
    setSelectedIncidentId(inc.id);
  };

  const handleResolveIncident = async (id: string) => {
    try {
      const updated = await api.updateIncidentStatus(id, "resolved");
      // update list
      setIncidents(prev => prev.map(i => i.id === id ? updated : i));
      // update detail
      if (selectedIncidentId === id) {
        setDetailedIncident(updated);
      }
    } catch (e) {
      console.error(e);
    }
  };

  const incidentColumns: Column<Incident>[] = [
    {
      key: "id",
      label: "ID",
      sortable: true,
      render: (item) => <span className="font-mono text-[#4C8DFF] font-semibold">{item.id}</span>
    },
    {
      key: "title",
      label: "Incident Cluster Title",
      sortable: true,
      render: (item) => <span className="font-sans font-bold text-console-text">{item.title}</span>
    },
    {
      key: "riskScore",
      label: "Agg Risk",
      sortable: true,
      render: (item) => (
        <span className={`font-mono font-black ${
          item.riskScore >= 80 ? "text-console-critical" : item.riskScore >= 50 ? "text-console-high" : "text-[#D29922]"
        }`}>
          {item.riskScore}%
        </span>
      )
    },
    {
      key: "alertsCount",
      label: "Detections",
      sortable: true,
      render: (item) => (
        <span className="px-2 py-0.5 rounded bg-[#131b26] border border-[#253346] text-xs font-mono text-console-muted">
          {item.alertsCount}
        </span>
      )
    },
    {
      key: "status",
      label: "State",
      sortable: true,
      render: (item) => <StatusTag status={item.status} />
    }
  ];

  // Heuristic correlation of actions to the active incident based on target IPs or technique alignment
  const getRelatedActions = () => {
    if (!detailedIncident) return [];
    const alerts = detailedIncident.alerts || [];
    const srcIps = Array.from(new Set(alerts.map(a => a.srcIp)));
    const dstIps = Array.from(new Set(alerts.map(a => a.dstIp)));

    return actions.filter(act => {
      const targetMatchesSrc = srcIps.some(ip => String(act.target).toLowerCase().includes(String(ip).toLowerCase()));
      const targetMatchesDst = dstIps.some(ip => String(act.target).toLowerCase().includes(String(ip).toLowerCase()));
      const techniqueMatches = act.technique?.id === detailedIncident.techniqueId;
      return targetMatchesSrc || targetMatchesDst || techniqueMatches;
    });
  };

  const relatedActions = getRelatedActions();

  // Order alerts chronologically by time (earliest first for sequential analysis)
  const orderedAlerts = detailedIncident
    ? [...(detailedIncident.alerts || [])].sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime())
    : [];

  const uniqueSourceIps = detailedIncident
    ? Array.from(new Set(detailedIncident.alerts.map(a => a.srcIp)))
    : [];

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="incidents-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="incidents-view-main">
      {/* Title */}
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
          Security Incident Clusters
        </h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Review automated alert correlation, impact vectors, and cluster remediation status
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        
        {/* Left column: Incident log list */}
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
              searchKey="title"
              searchPlaceholder="Filter by title..."
              onRowClick={handleIncidentClick}
              selectedRowId={selectedIncidentId || undefined}
              itemsPerPage={10}
            />
          </div>
        </div>

        {/* Right column: Selected Incident details */}
        <div className="lg:col-span-7 space-y-6" id="incidents-detail-pane">
          {detailedIncident ? (
            <div className="space-y-6 bg-console-panel border border-[#253346] rounded-md p-5 shadow-lg relative overflow-hidden">
              
              {/* Badge Overlay */}
              <div className="absolute top-0 right-0 p-4 font-mono text-[9px] text-console-muted select-none uppercase tracking-widest bg-[#121a25] border-b border-l border-[#253346] rounded-bl-md">
                INCIDENT ID: {detailedIncident.id}
              </div>

              {/* Title & Status Block */}
              <div className="space-y-3 pr-28 pb-4 border-b border-[#253346]">
                <div className="flex flex-wrap items-center gap-2">
                  <SeverityTag severity={detailedIncident.severity} />
                  <StatusTag status={detailedIncident.status} />
                </div>
                <h2 className="font-display font-extrabold text-lg sm:text-xl text-console-text">
                  {detailedIncident.title}
                </h2>
                <p className="font-sans text-xs text-console-muted leading-relaxed">
                  {detailedIncident.description}
                </p>
              </div>

              {/* Meta metrics grid */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 bg-[#0F1620] p-4 border border-[#253346] rounded-md">
                {/* 1. Aggregated Risk Score */}
                <div className="space-y-1.5">
                  <span className="text-[9px] uppercase font-mono text-console-muted tracking-wider block">
                    Aggregated Risk Score
                  </span>
                  <div className="flex items-center gap-3">
                    <span className={`font-mono text-2xl font-black ${
                      detailedIncident.riskScore >= 80 ? "text-console-critical" : detailedIncident.riskScore >= 50 ? "text-console-high" : "text-[#D29922]"
                    }`}>
                      {detailedIncident.riskScore}%
                    </span>
                    <div className="flex-1 h-2 bg-[#1b2531] rounded overflow-hidden">
                      <div 
                        className={`h-full rounded ${
                          detailedIncident.riskScore >= 80 ? "bg-console-critical" : detailedIncident.riskScore >= 50 ? "bg-console-high" : "bg-[#D29922]"
                        }`}
                        style={{ width: `${detailedIncident.riskScore}%` }}
                      ></div>
                    </div>
                  </div>
                </div>

                {/* 2. Primary MITRE Technique */}
                <div className="space-y-1.5 sm:border-l border-[#253346] sm:pl-4">
                  <span className="text-[9px] uppercase font-mono text-console-muted tracking-wider block">
                    Primary Technique
                  </span>
                  <div>
                    <TechniqueChip id={detailedIncident.techniqueId} name={detailedIncident.techniqueName} />
                    <span className="text-[9px] font-mono text-console-muted block mt-1 uppercase">TACTIC: Exfiltration</span>
                  </div>
                </div>

                {/* 3. Attack Source */}
                <div className="space-y-1.5 sm:border-l border-[#253346] sm:pl-4">
                  <span className="text-[9px] uppercase font-mono text-console-muted tracking-wider block">
                    Attack Source
                  </span>
                  <div className="space-y-1">
                    {uniqueSourceIps.map((ip, idx) => (
                      <span key={idx} className="font-mono text-xs text-white font-bold block bg-[#162744]/60 border border-[#4C8DFF]/20 px-2 py-0.5 rounded w-max">
                        {ip}
                      </span>
                    ))}
                    {uniqueSourceIps.length === 0 && (
                      <span className="font-mono text-xs text-console-muted">Unknown</span>
                    )}
                  </div>
                </div>
              </div>

              {/* Correlated Threats Timeline */}
              <div className="space-y-3">
                <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block flex items-center gap-1.5">
                  <Activity className="w-4 h-4 text-[#F85149]" />
                  1. Correlated Neural Threat Timeline
                </span>
                
                <div className="relative pl-6 border-l-2 border-[#253346] ml-3.5 space-y-5 py-2">
                  {orderedAlerts.map((alert, index) => (
                    <div key={alert.id} className="relative group">
                      
                      {/* Timeline Node Icon */}
                      <span className="absolute -left-[32px] top-1 w-3.5 h-3.5 rounded-full bg-[#0F1620] border-2 border-[#253346] flex items-center justify-center group-hover:border-[#4C8DFF] transition-all">
                        <span className={`w-1.5 h-1.5 rounded-full ${
                          alert.severity === "critical" ? "bg-console-critical" : alert.severity === "high" ? "bg-console-high" : "bg-[#D29922]"
                        }`} />
                      </span>

                      {/* Timeline detail block */}
                      <div 
                        onClick={() => onNavigate("Alerts", { alertId: alert.id })}
                        className="p-3 bg-[#0F1620] border border-[#253346] hover:border-[#4C8DFF] rounded transition-all cursor-pointer flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                      >
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <SeverityTag severity={alert.severity} />
                            <span className="font-display font-extrabold text-xs text-console-text group-hover:text-[#4C8DFF] transition-colors">
                              {alert.class}
                            </span>
                          </div>
                          
                          <div className="font-mono text-[10px] text-console-muted">
                            <span className="text-console-text font-bold">{alert.srcIp}</span> ➔ {alert.dstIp}
                          </div>

                          <div className="flex items-center gap-1.5 text-[9px] text-console-muted font-mono uppercase mt-1">
                            <Clock className="w-3 h-3" />
                            {new Date(alert.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          <TechniqueChip id={alert.techniqueId} name={alert.techniqueName} />
                          <div className="p-1 rounded bg-[#131b26] border border-[#253346] text-console-muted group-hover:text-white transition-colors" title="Inspect Explanation">
                            <ExternalLink className="w-3.5 h-3.5" />
                          </div>
                        </div>

                      </div>

                    </div>
                  ))}
                  
                  {orderedAlerts.length === 0 && (
                    <p className="font-sans text-xs text-console-muted">No correlated threat events registered.</p>
                  )}
                </div>
              </div>

              {/* Actions Taken for this Incident */}
              <div className="space-y-3 pt-2">
                <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider block flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-[#3FB950]" />
                  2. Remediation Responses Taken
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
                          <span className="font-mono text-xs text-[#E6EDF3] font-bold uppercase">{act.type}</span>
                          <span className="px-1.5 py-0.2 rounded bg-[#131b26] border border-[#253346] font-mono text-[9px] text-console-muted uppercase">
                            {act.autonomy}
                          </span>
                        </div>
                        <div className="font-mono text-[10px] text-console-muted">
                          TARGET: <span className="text-[#E6EDF3]">{act.target}</span>
                        </div>
                        <div className="font-sans text-[10px] text-console-muted flex items-center gap-1">
                          <span>Rule:</span>
                          <span className="font-mono text-[#4C8DFF] font-semibold">{act.policy}</span>
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        <div className="text-right flex flex-col items-end">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-mono font-bold uppercase ${
                            act.status === "applied" ? "bg-[#142618] border border-[#3FB950]/50 text-[#3FB950]" :
                            act.status === "pending" ? "bg-[#251f12] border border-[#D29922]/50 text-[#D29922]" :
                            act.status === "approved" ? "bg-[#122416] border border-[#3FB950]/50 text-[#3FB950]" :
                            act.status === "rejected" ? "bg-[#2d1a1a] border border-[#f85149]/40 text-console-critical" :
                            "bg-[#1c2531] border border-[#253346] text-console-muted"
                          }`}>
                            {act.status.replace("_", " ")}
                          </span>
                          <span className="text-[9px] font-mono text-console-muted uppercase mt-0.5">
                            {new Date(act.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                          </span>
                        </div>
                        <ArrowRight className="w-4 h-4 text-[#3FB950] opacity-0 group-hover:opacity-100 transition-opacity shrink-0" />
                      </div>

                    </div>
                  ))}

                  {relatedActions.length === 0 && (
                    <div className="p-3.5 bg-[#0F1620] border border-[#253346] border-dashed rounded text-center">
                      <p className="font-sans text-xs text-console-muted">No remediation actions have been initiated for this incident cluster yet.</p>
                      <button 
                        onClick={() => onNavigate("Actions & Approvals")}
                        className="mt-2 px-3 py-1 bg-[#162744] hover:bg-[#1f3761] text-xs font-mono text-[#4C8DFF] rounded uppercase border border-[#4C8DFF]/30 transition-all"
                      >
                        Stage Response Action
                      </button>
                    </div>
                  )}
                </div>
              </div>

              {/* MITRE Playbook Mitigation details */}
              <div className="p-3 bg-[#131b26] border border-[#253346] rounded-md space-y-1.5">
                <span className="font-mono text-[9px] text-[#4C8DFF] font-bold uppercase tracking-wider block flex items-center gap-1">
                  <Terminal className="w-3.5 h-3.5" /> Playbook Mitigation Playbook
                </span>
                <p className="font-sans text-[11px] text-[#E6EDF3] leading-relaxed">
                  Mitigation standard playbook: Block specific attack source IPs upstream using rate-limiting, and isolate associated network segments. Deploy immediate localized state audits on the compromised services.
                </p>
              </div>

              {/* Action Toolbar */}
              <div className="pt-4 border-t border-[#253346] flex flex-wrap justify-between items-center gap-3">
                <button
                  onClick={() => onNavigate("Actions & Approvals")}
                  className="font-mono text-xs text-[#4C8DFF] hover:underline uppercase flex items-center gap-1.5 cursor-pointer"
                >
                  <Shield className="w-4 h-4" />
                  <span>Staged Responses Workspace</span>
                </button>
                
                {detailedIncident.status !== "resolved" && (
                  <button
                    onClick={() => handleResolveIncident(detailedIncident.id)}
                    className="px-3.5 py-1.5 bg-[#122416] hover:bg-[#1c3a21] border border-[#3FB950] text-[#3FB950] rounded font-mono text-xs uppercase tracking-wider font-bold cursor-pointer transition-colors"
                  >
                    Resolve & Close Dossier
                  </button>
                )}
              </div>

            </div>
          ) : (
            <EmptyState
              title="No Incident Dossier Selected"
              description="Select an incident cluster dossier from the manager log on the left to review telemetry timeline, attack sources, and remediation actions."
            />
          )}
        </div>

      </div>
    </div>
  );
}
