/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Alert, Action, severityBand } from "../../api";
import { DataTable, Column } from "../DataTable";
import { JustificationPanel } from "../JustificationPanel";
import { AgentTracePanel } from "../AgentTracePanel";
import { RecoursePanel } from "../RecoursePanel";
import { SeverityTag, StatusTag } from "../Tags";
import { EmptyState, ErrorState } from "../FeedbackStates";
import { Filter } from "lucide-react";

interface AlertsProps {
  initialAlertId?: string;
  onNavigate: (page: string, params?: any) => void;
}

export function Alerts({ initialAlertId, onNavigate }: AlertsProps) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [selectedJustification, setSelectedJustification] = useState<Action["justification_json"] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [classFilter, setClassFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");

  const loadAlerts = async () => {
    setLoading(true);
    try {
      const data = await api.getAlerts({ limit: 200 });
      setAlerts(data.items);
      setError(null);

      if (initialAlertId) {
        const found = data.items.find((a) => a.id === initialAlertId);
        if (found) setSelectedAlert(found);
      } else if (data.items.length > 0 && !selectedAlert) {
        setSelectedAlert(data.items[0]);
      }
    } catch (e: any) {
      setError(e.message || "Couldn't load alerts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAlerts();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialAlertId]);

  // Load the real action/justification spawned for the selected alert.
  useEffect(() => {
    if (!selectedAlert) {
      setSelectedJustification(null);
      return;
    }
    let cancelled = false;
    api
      .getActions({ alertId: selectedAlert.id, limit: 1 })
      .then((page) => {
        if (!cancelled) setSelectedJustification(page.items[0]?.justification_json ?? null);
      })
      .catch(() => {
        if (!cancelled) setSelectedJustification(null);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedAlert]);

  const handleAlertClick = (alert: Alert) => setSelectedAlert(alert);

  const handleAck = async (id: string) => {
    try {
      const updated = await api.ackAlert(id);
      setAlerts((prev) => prev.map((a) => (a.id === id ? updated : a)));
      if (selectedAlert && selectedAlert.id === id) setSelectedAlert(updated);
    } catch (e) {
      console.error(e);
    }
  };

  const uniqueClasses: string[] = Array.from(new Set(alerts.map((a) => a.predicted_class)));

  const columns: Column<Alert>[] = [
    {
      key: "ts",
      label: "Time",
      sortable: true,
      render: (item) => (
        <span className="font-mono text-console-muted text-[11px]">
          {new Date(item.ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
        </span>
      ),
    },
    {
      key: "src_ip",
      label: "Source IP",
      sortable: true,
      render: (item) => <span className="font-mono text-[#E6EDF3] font-bold">{item.src_ip}</span>,
    },
    {
      key: "predicted_class",
      label: "Attack Class",
      sortable: true,
      render: (item) => <span className="font-sans font-semibold text-[#E6EDF3]">{item.predicted_class}</span>,
    },
    {
      key: "confidence",
      label: "Confidence",
      sortable: true,
      render: (item) => <span className="font-mono text-[#E6EDF3] font-medium">{Math.round(item.confidence * 100)}%</span>,
    },
    {
      key: "severity",
      label: "Severity",
      sortable: true,
      render: (item) => <SeverityTag severity={severityBand(item.severity).toLowerCase() as any} />,
    },
    {
      key: "status",
      label: "Status",
      sortable: true,
      render: (item) => <StatusTag status={item.status} />,
    },
  ];

  const applyFilters = (data: Alert[]) => {
    let filtered = [...data];
    if (statusFilter !== "all") filtered = filtered.filter((a) => a.status === statusFilter);
    if (classFilter !== "all") filtered = filtered.filter((a) => a.predicted_class === classFilter);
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

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load alerts" message={error} onRetry={loadAlerts} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="alerts-view-main">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">Threat Chronology &amp; Explanations</h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Inspect granular network classifications, SHAP/LIME feature attributions, and perturbation metrics
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div className="lg:col-span-5 flex flex-col bg-console-panel border border-[#253346] rounded-md overflow-hidden shadow-md h-[780px]" id="alerts-list-pane">
          <div className="flex flex-col p-3.5 bg-[#121a25] border-b border-[#253346] gap-3">
            <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
              <Filter className="w-4 h-4 text-[#4C8DFF]" />
              Threat Streams
            </span>

            <div className="grid grid-cols-2 gap-2">
              <select
                value={classFilter}
                onChange={(e) => setClassFilter(e.target.value)}
                className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[9px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer truncate"
                aria-label="Filter alerts by attack class"
              >
                <option value="all">ALL CLASSES</option>
                {uniqueClasses.map((c) => (
                  <option key={c} value={c}>
                    {c.toUpperCase()}
                  </option>
                ))}
              </select>

              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="px-2 py-1 bg-[#0F1620] border border-[#253346] rounded text-[9px] font-mono text-console-text uppercase focus:outline-none focus:ring-1 focus:ring-[#4C8DFF] cursor-pointer"
                aria-label="Filter alerts by status"
              >
                <option value="all">ALL STATUS</option>
                <option value="new">NEW</option>
                <option value="ack">ACKNOWLEDGED</option>
                <option value="closed">CLOSED</option>
              </select>
            </div>
          </div>

          <div className="grow overflow-hidden h-full">
            {alerts.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No Alerts Yet"
                  description="No alerts yet. Start a replay from Experiments to see detections."
                  actionButton={
                    <button
                      onClick={() => onNavigate("Experiments")}
                      className="px-3 py-1.5 bg-console-accent-dim border border-console-accent rounded font-mono text-xs font-bold uppercase text-console-accent"
                    >
                      Go to Experiments
                    </button>
                  }
                />
              </div>
            ) : (
              <DataTable
                columns={columns}
                data={alerts}
                searchKey="src_ip"
                searchPlaceholder="Search by Source IP..."
                filterComponent={applyFilters}
                onRowClick={handleAlertClick}
                selectedRowId={selectedAlert?.id}
                itemsPerPage={10}
              />
            )}
          </div>
        </div>

        <div className="lg:col-span-7 space-y-6" id="alerts-detail-pane">
          {selectedAlert ? (
            <JustificationPanel
              alertId={selectedAlert.id}
              predictedClass={selectedAlert.predicted_class}
              confidence={selectedAlert.confidence}
              severity={selectedAlert.severity}
              status={selectedAlert.status}
              justification={selectedJustification}
              onNavigate={onNavigate}
              footerActions={
                <div className="flex gap-2 w-full justify-between items-center">
                  <button
                    onClick={() => handleAck(selectedAlert.id)}
                    disabled={selectedAlert.status !== "new"}
                    className="px-2 py-0.5 rounded bg-[#0F1620] hover:bg-[#121a25] border border-[#253346] text-[10px] font-mono text-console-text uppercase disabled:opacity-30 cursor-pointer transition-colors"
                  >
                    Acknowledge
                  </button>

                  <button
                    onClick={() => onNavigate("Actions & Approvals", { alertId: selectedAlert.id })}
                    className="px-3 py-1.5 bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] text-white rounded font-mono text-xs uppercase tracking-wider font-bold cursor-pointer transition-colors"
                  >
                    View Prevention Actions
                  </button>
                </div>
              }
            />
          ) : null}

          {selectedAlert && <AgentTracePanel alertId={selectedAlert.id} />}

          {selectedAlert && (
            <RecoursePanel alertId={selectedAlert.id} initialRecourse={selectedJustification?.recourse} />
          )}

          {!selectedAlert && (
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
