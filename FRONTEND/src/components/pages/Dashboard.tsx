/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, Alert, Incident, Action } from "../../api";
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
import { SeverityTag, StatusTag, TechniqueChip } from "../Tags";
import { EmptyState } from "../FeedbackStates";

interface DashboardProps {
  onNavigate: (page: string, params?: any) => void;
}

export function Dashboard({ onNavigate }: DashboardProps) {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [actions, setActions] = useState<Action[]>([]);
  const [liveEvents, setLiveEvents] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const loadData = async () => {
    try {
      const alt = await api.getAlerts();
      const inc = await api.getIncidents();
      const act = await api.getPendingActions(); // Wired to getPendingActions()
      setAlerts(alt);
      setIncidents(inc);
      setActions(act);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // Refresh stats periodically to reflect background simulation progression
    const interval = setInterval(loadData, 3000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    // Subscribe to real-time engine stream over WebSocket (with local mock fallback if offline)
    const unsubscribe = api.getStream((event) => {
      setLiveEvents((prev) => [
        {
          id: `${Date.now()}-${Math.random()}`,
          timestamp: new Date().toISOString(),
          type: event.type,
          data: event.data
        },
        ...prev
      ].slice(0, 30)); // Keep last 30 stream events
      
      // Real-time update: automatically inject the alert/action to lists if not present
      if (event.type === "alert") {
        setAlerts((prev) => {
          if (prev.some(a => a.id === event.data.id)) return prev;
          return [event.data, ...prev];
        });
      } else if (event.type === "action") {
        setActions((prev) => {
          if (prev.some(a => a.id === event.data.id)) return prev;
          return [event.data, ...prev];
        });
      }
    });

    return () => {
      unsubscribe();
    };
  }, []);

  // Compute metrics
  const last24hAlerts = alerts.filter(a => {
    const d = new Date(a.timestamp);
    if (isNaN(d.getTime())) return true;
    return (Date.now() - d.getTime()) < 24 * 60 * 60 * 1000;
  });
  const alertsLast24hCount = last24hAlerts.length || alerts.length; // Fallback to all alerts if empty (due to seed dates)

  const openIncidentsCount = incidents.filter(i => i.status === "open").length;
  const pendingApprovalsCount = actions.filter(a => a.status === "pending").length;
  const flaggedExplanationsCount = alerts.filter(a => a.efm < 0.80).length;

  // Severity Distribution counts
  const severityCounts = {
    critical: alerts.filter(a => a.severity === "critical").length,
    high: alerts.filter(a => a.severity === "high").length,
    medium: alerts.filter(a => a.severity === "medium").length,
    low: alerts.filter(a => a.severity === "low").length
  };
  const totalAlerts = alerts.length || 1;

  if (loading) {
    return (
      <div className="p-6 space-y-6 animate-pulse animate-duration-1000" id="dashboard-loading">
        <div className="h-8 w-48 bg-console-panel rounded"></div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {[1, 2, 3, 4].map(i => (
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

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="dashboard-view">
      
      {/* 1. Header Segment */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
            ANALYST COMMAND DESK
          </h1>
          <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
            Real-time explainable defense state & mitigation authorization
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="font-mono text-[10px] text-console-muted">SYS ENGINE FEED:</span>
          <div className="flex items-center gap-1.5 px-2 py-1 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-positive">
            <Radio className="w-3.5 h-3.5 animate-pulse" />
            <span>STREAM ONLINE</span>
          </div>
        </div>
      </div>

      {/* 2. Top Metric Cards Row */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* Alerts Card */}
        <div 
          onClick={() => onNavigate("Alerts")}
          className="bg-console-panel border border-console-border hover:border-console-accent rounded-md p-4 flex items-center justify-between shadow-md transition-all cursor-pointer group"
          id="stat-card-alerts"
        >
          <div className="space-y-1">
            <span className="text-[10px] uppercase font-mono text-console-muted tracking-wider block">Alerts (last 24h)</span>
            <span className="text-2xl font-mono font-extrabold text-console-text group-hover:text-console-accent transition-colors">
              {alertsLast24hCount}
            </span>
            <span className="text-[10px] text-console-muted block">Out of {alerts.length} ingested</span>
          </div>
          <div className="p-3 bg-console-bg border border-console-border text-console-accent rounded">
            <Activity className="w-5 h-5" />
          </div>
        </div>

        {/* Incidents Card */}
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

        {/* Approvals Card */}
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

        {/* Flagged Explanations Card */}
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
            <span className="text-[10px] text-console-muted block">Low confidence (EFM &lt; 80%)</span>
          </div>
          <div className="p-3 bg-console-bg border border-console-border text-console-warning rounded">
            <Shield className="w-5 h-5" />
          </div>
        </div>
      </div>

      {alerts.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-8 bg-console-panel border border-console-border rounded-md text-center space-y-4" id="dashboard-empty">
          <AlertTriangle className="w-12 h-12 text-console-warning animate-pulse" />
          <h3 className="font-display font-bold text-sm uppercase tracking-widest text-console-text">
            No Alerts Detected
          </h3>
          <p className="text-xs max-w-md text-console-muted">
            No alerts yet. Start a replay from Experiments to see detections.
          </p>
          <button
            onClick={() => onNavigate("Experiments")}
            className="px-4 py-1.5 bg-console-accent-dim hover:bg-console-accent-dim/80 border border-console-accent rounded font-mono text-xs font-bold uppercase text-console-accent tracking-wider transition-colors flex items-center gap-2"
          >
            <Play className="w-3.5 h-3.5" />
            <span>Go to Experiments</span>
          </button>
        </div>
      ) : (
        /* 3. Main Data Dashboard Layout */
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          
          {/* Recent Alerts Feed & Live WebSocket Feed (Colspan 2) */}
          <div className="lg:col-span-2 space-y-6">
            
            {/* Attack Timeline Panel */}
            <div className="bg-console-panel border border-console-border rounded-md overflow-hidden flex flex-col shadow-md" id="attack-timeline">
              <div className="flex items-center justify-between p-4 bg-console-header-bg border-b border-console-border">
                <div className="flex items-center gap-2">
                  <Clock className="w-4 h-4 text-console-accent" />
                  <h2 className="font-display font-semibold text-xs uppercase tracking-wider">Attack Timeline</h2>
                </div>
                <button 
                  onClick={() => onNavigate("Alerts")} 
                  className="font-mono text-[10px] text-console-accent uppercase hover:underline flex items-center gap-1"
                >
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
                        <SeverityTag severity={alert.severity} />
                        <span className="font-display font-bold text-xs text-console-text group-hover:text-console-accent transition-colors">
                          {alert.class}
                        </span>
                        <span className="font-mono text-[9px] text-console-muted">
                          {alert.id}
                        </span>
                      </div>
                      <div className="flex items-center gap-3 text-[11px] font-mono text-console-muted">
                        <span>SRC IP: <span className="text-console-text font-bold font-mono">{alert.srcIp}</span></span>
                        <span>&rarr;</span>
                        <span>DST IP: <span className="text-console-text font-mono">{alert.dstIp}</span></span>
                      </div>
                    </div>

                    <div className="flex items-center gap-4 shrink-0 justify-between sm:justify-end">
                      <div className="text-right">
                        <span className="font-mono text-[9px] text-console-muted block">TIMESTAMP</span>
                        <span className="font-mono text-[10px] text-console-text">
                          {new Date(alert.timestamp).toLocaleTimeString() || alert.timestamp}
                        </span>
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
                  <span className="w-2 h-2 rounded-full bg-console-accent animate-ping" />
                  <span>LISTENING WS://LOCALHOST:8000/STREAM</span>
                </div>
              </div>

              <div className="p-4 bg-console-code-bg font-mono text-xs overflow-y-auto max-h-[250px] space-y-2 min-h-[140px]">
                {liveEvents.length === 0 ? (
                  <div className="flex flex-col items-center justify-center py-10 text-center text-console-muted">
                    <Zap className="w-6 h-6 mb-2 text-console-muted animate-pulse" />
                    <span>Awaiting live stream events from SentinelX sensors...</span>
                  </div>
                ) : (
                  liveEvents.map((event) => (
                    <div 
                      key={event.id}
                      className="p-2 bg-console-panel border border-console-border rounded font-mono text-[11px] leading-relaxed flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                    >
                      <div className="flex items-start sm:items-center gap-2">
                        {event.type === "alert" ? (
                          <span className="px-1.5 py-0.5 bg-console-accent-dim text-console-accent border border-console-accent/20 rounded text-[9px] font-bold">
                            ALERT
                          </span>
                        ) : (
                          <span className="px-1.5 py-0.5 bg-console-accent-dim text-console-accent border border-console-accent/20 rounded text-[9px] font-bold">
                            ACTION
                          </span>
                        )}
                        <div className="space-y-0.5">
                          {event.type === "alert" ? (
                            <div>
                              <span className="text-console-text font-bold">{event.data.class}</span>
                              <span className="text-console-muted font-mono ml-2">SRC: {event.data.srcIp}</span>
                            </div>
                          ) : (
                            <div>
                              <span className="text-console-accent font-bold">{event.data.type}</span>
                              <span className="text-console-muted font-mono ml-2">Target: {event.data.target}</span>
                            </div>
                          )}
                        </div>
                      </div>
                      <div className="flex items-center gap-2 text-console-muted shrink-0 text-right">
                        <span>CONFIDENCE: <strong className="text-console-text">{Math.round((event.data.efm || event.data.confidence || 0.8) * 100)}%</strong></span>
                        <span>•</span>
                        <span>{new Date(event.timestamp).toLocaleTimeString()}</span>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>

          </div>

          {/* Side Panel: Severity and Threat Breakdown */}
          <div className="space-y-6">
            
            {/* Severity Distribution Panel */}
            <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-4" id="severity-distribution">
              <div>
                <h2 className="font-display font-semibold text-xs uppercase tracking-wider text-console-text">
                  Severity Distribution
                </h2>
                <p className="text-[10px] text-console-muted uppercase font-mono mt-0.5">Alert density breakdown</p>
              </div>
              
              {/* Proportional Stacked Bar */}
              <div className="h-4 bg-console-input-bg rounded-full overflow-hidden flex border border-console-border">
                {severityCounts.critical > 0 && (
                  <div 
                    style={{ width: `${(severityCounts.critical / totalAlerts) * 100}%` }} 
                    className="h-full bg-console-critical transition-all duration-500 hover:opacity-80"
                    title={`Critical: ${severityCounts.critical}`}
                  />
                )}
                {severityCounts.high > 0 && (
                  <div 
                    style={{ width: `${(severityCounts.high / totalAlerts) * 100}%` }} 
                    className="h-full bg-red-500 transition-all duration-500 hover:opacity-80"
                    title={`High: ${severityCounts.high}`}
                  />
                )}
                {severityCounts.medium > 0 && (
                  <div 
                    style={{ width: `${(severityCounts.medium / totalAlerts) * 100}%` }} 
                    className="h-full bg-console-warning transition-all duration-500 hover:opacity-80"
                    title={`Medium: ${severityCounts.medium}`}
                  />
                )}
                {severityCounts.low > 0 && (
                  <div 
                    style={{ width: `${(severityCounts.low / totalAlerts) * 100}%` }} 
                    className="h-full bg-console-positive transition-all duration-500 hover:opacity-80"
                    title={`Low: ${severityCounts.low}`}
                  />
                )}
              </div>

              {/* Counts Grid */}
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

            {/* Live Actions Tracker Panel */}
            <div className="bg-console-panel border border-console-border rounded-md p-4 shadow-md space-y-4" id="mitigation-proposals">
              <div className="flex items-center justify-between border-b border-console-border pb-2">
                <div>
                  <h2 className="font-display font-semibold text-xs uppercase tracking-wider text-console-text">
                    Mitigation Proposals
                  </h2>
                  <p className="text-[10px] text-console-muted uppercase font-mono mt-0.5">Pending approvals</p>
                </div>
                <button 
                  onClick={() => onNavigate("Actions & Approvals")}
                  className="font-mono text-[9px] text-console-accent uppercase hover:underline"
                >
                  Staging Desk
                </button>
              </div>

              <div className="space-y-3 overflow-y-auto max-h-[220px]">
                {actions.length === 0 ? (
                  <p className="text-xs text-console-muted italic py-4 text-center">No staging actions pending.</p>
                ) : (
                  actions.map((act) => (
                    <div 
                      key={act.id}
                      className="p-2.5 rounded bg-console-input-bg border border-console-border flex flex-col gap-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-display font-bold text-[11px] text-console-text uppercase tracking-wider">{act.type}</span>
                        <StatusTag status={act.status} />
                      </div>
                      <div className="flex items-center justify-between text-[10px] font-mono text-console-muted">
                        <span>Target: <span className="text-console-text truncate font-bold max-w-[120px] inline-block">{act.target}</span></span>
                        <span>Risk: <span className="text-console-critical font-bold">{act.riskScore}%</span></span>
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
