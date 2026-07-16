/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Alert } from "../../api";
import { DataTable, Column } from "../DataTable";
import { JustificationPanel } from "../JustificationPanel";
import { SeverityTag, StatusTag } from "../Tags";
import { EmptyState } from "../FeedbackStates";
import { Filter } from "lucide-react";

interface AlertsProps {
  initialAlertId?: string;
  onNavigate: (page: string, params?: any) => void;
}

export function Alerts({ initialAlertId, onNavigate }: AlertsProps) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [loading, setLoading] = useState(true);

  // Filters state
  const [timeRangeFilter, setTimeRangeFilter] = useState<string>("all");
  const [classFilter, setClassFilter] = useState<string>("all");
  const [severityFilter, setSeverityFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");

  const loadAlerts = async () => {
    try {
      const data = await api.getAlerts();
      setAlerts(data);
      
      // Auto-select initial or first alert
      if (initialAlertId) {
        const found = data.find(a => a.id === initialAlertId);
        if (found) setSelectedAlert(found);
      } else if (data.length > 0 && !selectedAlert) {
        setSelectedAlert(data[0]);
      }
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAlerts();
  }, [initialAlertId]);

  const handleAlertClick = (alert: Alert) => {
    setSelectedAlert(alert);
  };

  const handleStatusChange = async (id: string, newStatus: "open" | "reviewed" | "resolved") => {
    try {
      const updated = await api.updateAlertStatus(id, newStatus);
      // update list
      setAlerts(prev => prev.map(a => a.id === id ? updated : a));
      // update active selection
      if (selectedAlert && selectedAlert.id === id) {
        setSelectedAlert(updated);
      }
    } catch (e) {
      console.error(e);
    }
  };

  // Unique attack classes extracted dynamically from data for filter dropdown
  const uniqueClasses = Array.from(new Set(alerts.map(a => a.class))) as string[];

  // Column Definitions
  const columns: Column<Alert>[] = [
    {
      key: "timestamp",
      label: "Time",
      sortable: true,
      render: (item) => (
        <span className="font-mono text-console-muted text-[11px]">
          {new Date(item.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
        </span>
      )
    },
    {
      key: "srcIp",
      label: "Source IP",
      sortable: true,
      render: (item) => <span className="font-mono text-[#E6EDF3] font-bold">{item.srcIp}</span>
    },
    {
      key: "class",
      label: "Attack Class",
      sortable: true,
      render: (item) => <span className="font-sans font-semibold text-[#E6EDF3]">{item.class}</span>
    },
    {
      key: "confidence",
      label: "Confidence",
      sortable: true,
      render: (item) => <span className="font-mono text-[#E6EDF3] font-medium">{Math.round(item.confidence * 100)}%</span>
    },
    {
      key: "severity",
      label: "Severity",
      sortable: true,
      render: (item) => <SeverityTag severity={item.severity} />
    },
    {
      key: "status",
      label: "Status",
      sortable: true,
      render: (item) => <StatusTag status={item.status} />
    }
  ];

  // Filters Applier Function
  const applyFilters = (data: Alert[]) => {
    let filtered = [...data];
    if (severityFilter !== "all") {
      filtered = filtered.filter(a => a.severity === severityFilter);
    }
    if (statusFilter !== "all") {
      filtered = filtered.filter(a => a.status === statusFilter);
    }
    if (classFilter !== "all") {
      filtered = filtered.filter(a => a.class === classFilter);
    }
    if (timeRangeFilter !== "all") {
      const now = Date.now();
      filtered = filtered.filter(a => {
        const d = new Date(a.timestamp).getTime();
        if (isNaN(d)) return true;
        const diffHours = (now - d) / (1000 * 60 * 60);
        if (timeRangeFilter === "1h") return diffHours <= 1;
        if (timeRangeFilter === "24h") return diffHours <= 24;
        return true;
      });
    }
    return filtered;
  };

  if (loading) {
    return (
      <div className="p-6 space-y-4 animate-pulse" id="alerts-loading">
        <div className="h-6 w-32 bg-console-panel rounded"></div>
        <div className="h-96 bg-console-panel rounded-md"></div>
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="alerts-view-main">
      {/* Page Title */}
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
          Threat Chronology & Explanations
        </h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Inspect granular network classifications, SHAP/LIME feature attributions, and perturbation metrics
        </p>
      </div>

      {/* Grid Dual-Pane layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        
        {/* Left Pane: Alerts Table (Grid col span 5) */}
        <div className="lg:col-span-5 flex flex-col bg-console-panel border border-[#253346] rounded-md overflow-hidden shadow-md h-[780px]" id="alerts-list-pane">
          <div className="flex flex-col p-3.5 bg-[#121a25] border-b border-[#253346] gap-3">
            <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
              <Filter className="w-4 h-4 text-[#4C8DFF]" />
              Threat Streams
            </span>
            
            {/* Table Filters - High Density Flow Row */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              <select
                value={timeRangeFilter}
                onChange={e => setTimeRangeFilter(e.target.value)}
                className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[9px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer"
                aria-label="Filter alerts by time range"
              >
                <option value="all">ALL TIME</option>
                <option value="1h">LAST 1H</option>
                <option value="24h">LAST 24H</option>
              </select>

              <select
                value={classFilter}
                onChange={e => setClassFilter(e.target.value)}
                className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[9px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer truncate"
                aria-label="Filter alerts by attack class"
              >
                <option value="all">ALL CLASSES</option>
                {uniqueClasses.map(c => (
                  <option key={c} value={c}>{c.toUpperCase()}</option>
                ))}
              </select>

              <select
                value={severityFilter}
                onChange={e => setSeverityFilter(e.target.value)}
                className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[9px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer"
                aria-label="Filter alerts by severity"
              >
                <option value="all">ALL SEV</option>
                <option value="critical">CRIT</option>
                <option value="high">HIGH</option>
                <option value="medium">MED</option>
                <option value="low">LOW</option>
              </select>

              <select
                value={statusFilter}
                onChange={e => setStatusFilter(e.target.value)}
                className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[9px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer"
                aria-label="Filter alerts by status"
              >
                <option value="all">ALL STATUS</option>
                <option value="open">OPEN</option>
                <option value="reviewed">REVIEWED</option>
                <option value="resolved">RESOLVED</option>
              </select>
            </div>
          </div>

          <div className="grow overflow-hidden h-full">
            <DataTable
              columns={columns}
              data={alerts}
              searchKey="srcIp"
              searchPlaceholder="Search by Source IP..."
              filterComponent={applyFilters}
              onRowClick={handleAlertClick}
              selectedRowId={selectedAlert?.id}
              itemsPerPage={10}
            />
          </div>
        </div>

        {/* Right Pane: Alert Justification Panel (Grid col span 7) */}
        <div className="lg:col-span-7 space-y-6" id="alerts-detail-pane">
          {selectedAlert ? (
            <JustificationPanel
              actionId={selectedAlert.id}
              type={`Threat Detection: ${selectedAlert.class}`}
              target={`SRC ${selectedAlert.srcIp} ➔ DST ${selectedAlert.dstIp}`}
              riskScore={Math.round(selectedAlert.confidence * 100)}
              riskBand={selectedAlert.severity}
              evidence={selectedAlert.shapFeatures}
              technique={{
                id: selectedAlert.techniqueId,
                name: selectedAlert.techniqueName,
                tactic: selectedAlert.severity === "critical" ? "Impact" : "Initial Access",
                mitigation: `Isolate infected endpoints, block offending IP address ${selectedAlert.srcIp} upstream, and trigger localized microsegmentation.`
              }}
              narrative={selectedAlert.narrative}
              efm={selectedAlert.efm}
              rollbackInfo="Dynamic rule rollbacks fully supported"
              policy={`POL-RULE-${selectedAlert.techniqueId}`}
              autonomy="semi-autonomous"
              status={selectedAlert.status}
              onNavigate={onNavigate}
              footerActions={
                <div className="flex gap-2 w-full justify-between items-center">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[10px] text-console-muted">SET STATE:</span>
                    <button
                      onClick={() => handleStatusChange(selectedAlert.id, "reviewed")}
                      disabled={selectedAlert.status === "reviewed"}
                      className="px-2 py-0.5 rounded bg-[#0F1620] hover:bg-[#121a25] border border-[#253346] text-[10px] font-mono text-console-text uppercase disabled:opacity-30 cursor-pointer transition-colors"
                    >
                      REVIEWED
                    </button>
                    <button
                      onClick={() => handleStatusChange(selectedAlert.id, "resolved")}
                      disabled={selectedAlert.status === "resolved"}
                      className="px-2 py-0.5 rounded bg-[#0F1620] hover:bg-[#121a25] border border-[#253346] text-[10px] font-mono text-console-text uppercase disabled:opacity-30 cursor-pointer transition-colors"
                    >
                      RESOLVED
                    </button>
                  </div>
                  
                  <button
                    onClick={() => onNavigate("Actions & Approvals", { targetIp: selectedAlert.srcIp, alertClass: selectedAlert.class })}
                    className="px-3 py-1.5 bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] text-white rounded font-mono text-xs uppercase tracking-wider font-bold cursor-pointer transition-colors"
                  >
                    Stage Firewall Block
                  </button>
                </div>
              }
            />
          ) : (
            <EmptyState
              title="No Alert Selected"
              description="Select a threat record from the chronology list to review explanation narrative justification, MITRE mappings, and perturbation details."
            />
          )}
        </div>

      </div>
    </div>
  );
}
