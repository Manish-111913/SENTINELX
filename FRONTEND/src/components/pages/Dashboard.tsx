/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Alert, Incident, Action, WSEvent, E3Metrics, severityBand } from "../../api";
import {
  AlertTriangle,
  ShieldCheck,
  Activity,
  Radio,
  ArrowUpRight,
  ArrowRight,
  Shield,
  Terminal,
  Clock,
  Zap,
  Play
} from "lucide-react";
import { SeverityTag, StatusTag } from "../Tags";
import { ErrorState } from "../FeedbackStates";

interface DashboardProps {
  onNavigate: (page: string, params?: any) => void;
  streamEvent: WSEvent | null;
  wsStatus: "connecting" | "connected" | "disconnected";
}

interface LiveEntry {
  id: string;
  ts: string;
  event: WSEvent;
}

export function Dashboard({ onNavigate, streamEvent, wsStatus }: DashboardProps) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [pendingActions, setPendingActions] = useState<Action[]>([]);
  const [e3, setE3] = useState<E3Metrics | null>(null);
  const [liveEvents, setLiveEvents] = useState<LiveEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [alertsPage, inc, actionsPage, e3Metrics] = await Promise.all([
        api.getAlerts({ limit: 50 }),
        api.getIncidents(),
        api.getActions({ status: "pending", limit: 100 }),
        api.getE3Metrics().catch(() => null), // E3 has no data until narration has run — not fatal.
      ]);
      setAlerts(alertsPage.items);
      setIncidents(inc);
      setPendingActions(actionsPage.items);
      setE3(e3Metrics);
      setError(null);
    } catch (e: any) {
      setError(e.message || "Couldn't load dashboard data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    const interval = setInterval(loadData, 10000);
    return () => clearInterval(interval);
  }, []);

  // Real WS events (from App.tsx's single global subscription): log them in
  // the live feed panel with whatever fields the event actually carries
  // (these are lightweight notification payloads, not full objects — see
  // app/services/events.py — so lists are refreshed from the real API
  // rather than reconstructed from a partial push payload).
  useEffect(() => {
    if (!streamEvent) return;
    setLiveEvents((prev) =>
      [{ id: `${Date.now()}-${Math.random()}`, ts: new Date().toISOString(), event: streamEvent }, ...prev].slice(
        0,
        30
      )
    );
    loadData();
  }, [streamEvent]);

  const openIncidentsCount = incidents.filter((i) => i.status === "open").length;
  const pendingApprovalsCount = pendingActions.length;
  const flaggedExplanationsCount =
    e3 && e3.count && e3.flagged_rate !== null ? Math.round(e3.flagged_rate * e3.count) : 0;

  const severityCounts = { critical: 0, high: 0, medium: 0, low: 0 };
  for (const a of alerts) {
    const band = severityBand(a.severity).toLowerCase() as "critical" | "high" | "medium" | "low";
    severityCounts[band] += 1;
  }
  const totalAlerts = alerts.length || 1;

  if (loading) {
    return (
      <div className="p-6 space-y-6 animate-pulse animate-duration-1000" id="dashboard-loading">
        <div className="h-8 w-48 bg-console-panel rounded"></div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-24 bg-console-panel border border-[#253346] rounded-md"></div>
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 h-96 bg-console-panel border border-[#253346] rounded-md"></div>
          <div className="h-96 bg-console-panel border border-[#253346] rounded-md"></div>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load dashboard" message={error} onRetry={loadData} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="dashboard-view">
      {/* 1. Header Segment */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
            ANALYST COMMAND DESK
          </h1>
          <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
            Real-time explainable defense state &amp; mitigation authorization
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-mono text-[10px] text-console-muted">SYS ENGINE FEED:</span>
          <div
            className={`flex items-center gap-1.5 px-2 py-1 bg-console-input-bg border border-console-border rounded text-xs font-mono ${
              wsStatus === "connected" ? "text-console-positive" : "text-console-muted"
            }`}
          >
            <Radio className={`w-3.5 h-3.5 ${wsStatus === "connected" ? "animate-pulse" : ""}`} />
            <span>{wsStatus === "connected" ? "STREAM ONLINE" : wsStatus === "connecting" ? "CONNECTING…" : "STREAM OFFLINE"}</span>
          </div>
        </div>
      </div>

      {/* 2. Top Metric Cards Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <div
          onClick={() => onNavigate("Alerts")}
          className="bg-console-panel border border-console-border hover:border-console-accent rounded-md p-4 flex items-center justify-between shadow-md transition-all cursor-pointer group"
          id="stat-card-alerts"
        >
          <div className="space-y-1">
            <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider block">Alerts (recent)</span>
            <span className="text-2xl font-mono font-extrabold text-console-text group-hover:text-console-accent transition-colors">
              {alerts.length}
            </span>
            <span className="text-[10px] text-console-muted block">Latest 50 ingested</span>
          </div>
          <div className="p-3 bg-console-bg border border-console-border text-console-accent rounded">
            <Activity className="w-5 h-5" />
          </div>
        </div>

        <div
          onClick={() => onNavigate("Incidents")}
          className="bg-console-panel border border-console-border hover:border-console-critical rounded-md p-4 flex items-center justify-between shadow-md transition-all cursor-pointer group"
          id="stat-card-incidents"
        >
          <div className="space-y-1">
            <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider block">Open Incidents</span>
            <span className="text-2xl font-mono font-extrabold text-console-text group-hover:text-console-critical transition-colors">
              {openIncidentsCount}
            </span>
            <span className="text-[10px] text-console-muted block">Correlated clusters</span>
          </div>
          <div className="p-3 bg-console-bg border border-console-border text-console-critical rounded">
            <AlertTriangle className="w-5 h-5" />
          </div>
        </div>

        <div
          onClick={() => onNavigate("Actions & Approvals")}
          className="bg-console-panel border border-console-border hover:border-console-accent rounded-md p-4 flex items-center justify-between shadow-md transition-all cursor-pointer group"
          id="stat-card-actions"
        >
          <div className="space-y-1">
            <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider block">Pending Approvals</span>
            <span className="text-2xl font-mono font-extrabold text-console-text group-hover:text-console-accent transition-colors">
              {pendingApprovalsCount}
            </span>
            <span className="text-[10px] text-console-muted block">Mitigation staging actions</span>
          </div>
          <div className="p-3 bg-console-bg border border-console-border text-console-accent rounded">
            <ShieldCheck className="w-5 h-5" />
          </div>
        </div>

        <div
          onClick={() => onNavigate("Explanations")}
          className="bg-console-panel border border-console-border hover:border-console-warning rounded-md p-4 flex items-center justify-between shadow-md transition-all cursor-pointer group"
          id="stat-card-explanations"
        >
          <div className="space-y-1">
            <span className="text-[10px] uppercase font-mono text-console-warning tracking-wider font-bold block">Flagged Explanations</span>
            <span className="text-2xl font-mono font-extrabold text-console-text group-hover:text-console-warning transition-colors">
              {flaggedExplanationsCount}
            </span>
            <span className="text-[10px] text-console-muted block">EFM below threshold (of {e3?.count ?? 0})</span>
          </div>
          <div className="p-3 bg-console-bg border border-console-border text-console-warning rounded">
            <Shield className="w-5 h-5" />
          </div>
        </div>
      </div>

      {alerts.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-8 bg-console-panel border border-console-border rounded-md text-center space-y-4" id="dashboard-empty">
          <AlertTriangle className="w-12 h-12 text-console-warning animate-pulse" />
          <h3 className="font-display font-bold text-sm uppercase tracking-widest text-console-text">No Alerts Detected</h3>
          <p className="text-xs max-w-md text-console-muted">No alerts yet. Start a replay from Experiments to see detections.</p>
          <button
            onClick={() => onNavigate("Experiments")}
            className="px-4 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent rounded font-mono text-xs font-bold uppercase text-console-accent tracking-wider transition-colors flex items-center gap-2"
          >
            <Play className="w-3.5 h-3.5" />
            <span>Go to Experiments</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            {/* Attack Timeline Panel */}
            <div className="bg-console-panel border border-console-border rounded-md overflow-hidden flex flex-col shadow-md" id="attack-timeline">
              <div className="flex items-center justify-between p-4 bg-console-header-bg border-b border-console-border">
                <div className="flex items-center gap-2">
                  <Clock className="w-4 h-4 text-console-accent" />
                  <h2 className="font-display font-semibold text-xs uppercase tracking-wider">Attack Timeline</h2>
                </div>
                <button onClick={() => onNavigate("Alerts")} className="font-mono text-[10px] text-console-accent uppercase hover:underline flex items-center gap-1">
                  <span>Full Logs</span>
                  <ArrowUpRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="divide-y divide-console-border overflow-y-auto max-h-[350px]">
                {alerts.slice(0, 10).map((alert) => (
                  <div
                    key={alert.id}
                    onClick={() => onNavigate("Alerts", { alertId: alert.id })}
                    className="p-3.5 hover:bg-console-bg hover:text-console-text cursor-pointer transition-colors flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 group"
                  >
                    <div className="space-y-1.5">
                      <div className="flex items-center flex-wrap gap-2">
                        <SeverityTag severity={severityBand(alert.severity).toLowerCase() as any} />
                        <span className="font-display font-bold text-xs text-console-text group-hover:text-console-accent transition-colors">
                          {alert.predicted_class}
                        </span>
                        <span className="font-mono text-[9px] text-console-muted">{alert.id.slice(0, 8)}</span>
                        {alert.duplicate_count > 1 && (
                          <span className="font-mono text-[9px] text-console-warning">×{alert.duplicate_count}</span>
                        )}
                      </div>
                      <div className="flex items-center gap-3 text-[11px] font-mono text-console-muted">
                        <span>
                          SRC IP: <span className="text-console-text font-bold font-mono">{alert.src_ip}</span>
                        </span>
                        <span>&rarr;</span>
                        <span>
                          DST IP: <span className="text-console-text font-mono">{alert.dst_ip}</span>
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-4 shrink-0 justify-between sm:justify-end">
                      <div className="text-right">
                        <span className="font-mono text-[9px] text-console-muted block">TIMESTAMP</span>
                        <span className="font-mono text-[10px] text-console-text">{new Date(alert.ts).toLocaleTimeString()}</span>
                      </div>
                      <ArrowRight className="w-4 h-4 text-console-muted opacity-0 group-hover:opacity-100 transition-opacity" />
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Live Feed Panel */}
            <div className="bg-console-panel border border-console-border rounded-md overflow-hidden flex flex-col shadow-md" id="live-feed-panel">
              <div className="flex items-center justify-between p-4 bg-console-header-bg border-b border-console-border">
                <div className="flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-console-accent" />
                  <h2 className="font-display font-semibold text-xs uppercase tracking-wider">Live Feed</h2>
                </div>
                <div className="flex items-center gap-1.5 font-mono text-[9px] text-console-muted bg-console-bg border border-console-border px-2 py-0.5 rounded">
                  <span className={`w-2 h-2 rounded-full bg-console-accent ${wsStatus === "connected" ? "animate-ping" : ""}`} />
                  <span>WS /STREAM {wsStatus.toUpperCase()}</span>
                </div>
              </div>

              <div className="p-4 bg-console-code-bg font-mono text-xs overflow-y-auto max-h-[250px] space-y-2 min-h-[140px]">
                {liveEvents.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-10 text-center text-console-muted">
                    <Zap className="w-6 h-6 mb-2 text-console-muted animate-pulse" />
                    <span>Awaiting live stream events from SentinelX sensors...</span>
                  </div>
                ) : (
                  liveEvents.map((entry) => (
                    <div
                      key={entry.id}
                      className="p-2 bg-console-panel border border-console-border rounded font-mono text-[11px] leading-relaxed flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div className="flex items-start sm:items-center gap-2">
                        <span className="px-1.5 py-0.5 bg-console-accent-dim text-console-accent border border-console-accent/20 rounded text-[9px] font-bold uppercase">
                          {entry.event.type.replace(/_/g, " ")}
                        </span>
                        <span className="text-console-muted truncate max-w-[280px]">
                          {JSON.stringify(entry.event.payload)}
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-console-muted shrink-0 text-right">
                        <span>{new Date(entry.ts).toLocaleTimeString()}</span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          {/* Side Panel */}
          <div className="space-y-6">
            <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-4" id="severity-distribution">
              <div>
                <h2 className="font-display font-semibold text-xs uppercase tracking-wider text-console-text">Severity Distribution</h2>
                <p className="text-[10px] text-console-muted uppercase font-mono mt-0.5">Alert density breakdown</p>
              </div>

              <div className="h-4 bg-console-input-bg rounded-full overflow-hidden flex border border-console-border">
                {severityCounts.critical > 0 && (
                  <div style={{ width: `${(severityCounts.critical / totalAlerts) * 100}%` }} className="h-full bg-console-critical transition-all duration-500 hover:opacity-80" title={`Critical: ${severityCounts.critical}`} />
                )}
                {severityCounts.high > 0 && (
                  <div style={{ width: `${(severityCounts.high / totalAlerts) * 100}%` }} className="h-full bg-red-500 transition-all duration-500 hover:opacity-80" title={`High: ${severityCounts.high}`} />
                )}
                {severityCounts.medium > 0 && (
                  <div style={{ width: `${(severityCounts.medium / totalAlerts) * 100}%` }} className="h-full bg-console-warning transition-all duration-500 hover:opacity-80" title={`Medium: ${severityCounts.medium}`} />
                )}
                {severityCounts.low > 0 && (
                  <div style={{ width: `${(severityCounts.low / totalAlerts) * 100}%` }} className="h-full bg-console-positive transition-all duration-500 hover:opacity-80" title={`Low: ${severityCounts.low}`} />
                )}
              </div>

              <div className="grid grid-cols-2 gap-3.5 text-xs font-mono">
                <div className="flex items-center gap-2 p-1.5 bg-console-bg border border-console-border rounded">
                  <span className="w-2.5 h-2.5 rounded-full bg-console-critical shrink-0" />
                  <span className="text-console-muted text-[11px]">Critical:</span>
                  <span className="font-bold text-console-critical ml-auto">{severityCounts.critical}</span>
                </div>
                <div className="flex items-center gap-2 p-1.5 bg-console-bg border border-console-border rounded">
                  <span className="w-2.5 h-2.5 rounded-full bg-red-500 shrink-0" />
                  <span className="text-console-muted text-[11px]">High:</span>
                  <span className="font-bold text-red-500 ml-auto">{severityCounts.high}</span>
                </div>
                <div className="flex items-center gap-2 p-1.5 bg-console-bg border border-console-border rounded">
                  <span className="w-2.5 h-2.5 rounded-full bg-console-warning shrink-0" />
                  <span className="text-console-muted text-[11px]">Medium:</span>
                  <span className="font-bold text-console-warning ml-auto">{severityCounts.medium}</span>
                </div>
                <div className="flex items-center gap-2 p-1.5 bg-console-bg border border-console-border rounded">
                  <span className="w-2.5 h-2.5 rounded-full bg-console-positive shrink-0" />
                  <span className="text-console-muted text-[11px]">Low:</span>
                  <span className="font-bold text-console-positive ml-auto">{severityCounts.low}</span>
                </div>
              </div>
            </div>

            <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-4" id="mitigation-proposals">
              <div className="flex items-center justify-between border-b border-console-border pb-2">
                <div>
                  <h2 className="font-display font-semibold text-xs uppercase tracking-wider text-console-text">Mitigation Proposals</h2>
                  <p className="text-[10px] text-console-muted uppercase font-mono mt-0.5">Pending approvals</p>
                </div>
                <button onClick={() => onNavigate("Actions & Approvals")} className="font-mono text-[9px] text-console-accent uppercase hover:underline">
                  Staging Desk
                </button>
              </div>

              <div className="space-y-3 overflow-y-auto max-h-[220px]">
                {pendingActions.length === 0 ? (
                  <p className="text-xs text-console-muted italic py-4 text-center">No staging actions pending.</p>
                ) : (
                  pendingActions.map((act) => (
                    <div key={act.id} className="p-2.5 rounded bg-console-input-bg border border-console-border flex flex-col gap-1.5">
                      <div className="flex items-center justify-between">
                        <span className="font-display font-bold text-[11px] text-console-text uppercase tracking-wider">
                          {act.action_type.replace(/_/g, " ")}
                        </span>
                        <StatusTag status={act.status} />
                      </div>
                      <div className="flex items-center justify-between text-[10px] font-mono text-console-muted">
                        <span>
                          Target: <span className="text-console-text truncate font-bold max-w-[120px] inline-block">{act.target}</span>
                        </span>
                        <span>
                          Risk: <span className="text-console-critical font-bold">{act.justification_json.risk_band}</span>
                        </span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
