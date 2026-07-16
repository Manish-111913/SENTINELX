/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, AuditLog } from "../../api";
import { ClipboardList, Shield, Filter, ChevronRight, ChevronDown, Calendar, User, Tag, Copy, Check, RotateCcw } from "lucide-react";

export function AuditPage() {
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  
  // Unique filter items for dropdowns
  const [uniqueActors, setUniqueActors] = useState<string[]>([]);
  const [uniqueEvents, setUniqueEvents] = useState<string[]>([]);

  // Filters State
  const [actorFilter, setActorFilter] = useState("all");
  const [eventFilter, setEventFilter] = useState("all");
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");

  // UI state
  const [expandedLogIds, setExpandedLogIds] = useState<Set<string>>(new Set());
  const [copiedLogId, setCopiedLogId] = useState<string | null>(null);

  // Fetch all unique categories once on load to populate filters
  useEffect(() => {
    const loadMetadata = async () => {
      try {
        const allLogs = await api.getAuditLogs();
        const actors = Array.from(new Set(allLogs.map(l => l.actor)));
        const events = Array.from(new Set(allLogs.map(l => l.event)));
        setUniqueActors(actors);
        setUniqueEvents(events);
      } catch (e) {
        console.error(e);
      }
    };
    loadMetadata();
  }, []);

  // Fetch filtered logs reactively whenever filters change
  const loadAuditLogs = async () => {
    try {
      setLoading(true);
      const filters = {
        actor: actorFilter !== "all" ? actorFilter : undefined,
        event: eventFilter !== "all" ? eventFilter : undefined,
        startTime: startTime ? new Date(startTime).toISOString() : undefined,
        endTime: endTime ? new Date(endTime).toISOString() : undefined
      };
      const data = await api.getAudit(filters);
      setLogs(data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAuditLogs();
  }, [actorFilter, eventFilter, startTime, endTime]);

  const toggleExpand = (id: string) => {
    setExpandedLogIds(prev => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const handleCopyJson = (id: string, json: any) => {
    if (!json) return;
    navigator.clipboard.writeText(JSON.stringify(json, null, 2));
    setCopiedLogId(id);
    setTimeout(() => setCopiedLogId(null), 2000);
  };

  const handleClearFilters = () => {
    setActorFilter("all");
    setEventFilter("all");
    setStartTime("");
    setEndTime("");
  };

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="audit-view-main">
      {/* Title */}
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">
          SENTINELX Immutable Audit Trail
        </h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Read-only system ledger tracking operator logins, staging validations, policy changes, and autonomous microsegmentation dispatches
        </p>
      </div>

      {/* Filter Control Board */}
      <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-4 shadow-sm" id="audit-filter-board">
        <div className="flex items-center justify-between border-b border-console-border pb-2">
          <div className="flex items-center gap-1.5 text-xs font-mono text-console-positive font-bold uppercase tracking-wider">
            <Filter className="w-4 h-4" />
            <span>Search & Filter Cryptographic Trail</span>
          </div>
          <button
            onClick={handleClearFilters}
            className="flex items-center gap-1 px-2.5 py-1 bg-console-bg hover:bg-console-border border border-console-border rounded font-mono text-[10px] text-console-muted hover:text-console-text uppercase transition-colors cursor-pointer"
            title="Reset all filters"
          >
            <RotateCcw className="w-3 h-3" />
            <span>Reset Filters</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          {/* Actor Select */}
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <User className="w-3 h-3" />
              Operator / Actor
            </label>
            <select
              value={actorFilter}
              onChange={e => setActorFilter(e.target.value)}
              className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive"
            >
              <option value="all">ALL OPERATORS</option>
              {uniqueActors.map(actor => (
                <option key={actor} value={actor}>{actor}</option>
              ))}
            </select>
          </div>

          {/* Event Select */}
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <Tag className="w-3 h-3" />
              Event Class
            </label>
            <select
              value={eventFilter}
              onChange={e => setEventFilter(e.target.value)}
              className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive"
            >
              <option value="all">ALL EVENTS</option>
              {uniqueEvents.map(evt => (
                <option key={evt} value={evt}>{evt}</option>
              ))}
            </select>
          </div>

          {/* Start Time */}
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              Start Range
            </label>
            <input
              type="datetime-local"
              value={startTime}
              onChange={e => setStartTime(e.target.value)}
              className="w-full p-1.5 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive"
              aria-label="Start range date-time"
            />
          </div>

          {/* End Time */}
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              End Range
            </label>
            <input
              type="datetime-local"
              value={endTime}
              onChange={e => setEndTime(e.target.value)}
              className="w-full p-1.5 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive"
              aria-label="End range date-time"
            />
          </div>
        </div>
      </div>

      {/* Audit Logs Table */}
      <div className="bg-console-panel border border-console-border rounded-md overflow-hidden shadow-md flex flex-col" id="audit-logs-panel">
        <div className="p-3.5 bg-console-header-bg border-b border-console-border flex items-center justify-between">
          <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
            <ClipboardList className="w-4 h-4 text-console-positive" />
            Compliance Record Ledger
          </span>
          <span className="font-mono text-[10px] text-console-muted">
            {logs.length} ledger logs synchronized
          </span>
        </div>

        {loading ? (
          <div className="p-12 text-center text-console-muted font-mono text-xs space-y-2">
            <div className="w-6 h-6 border-2 border-console-positive border-t-transparent rounded-full animate-spin mx-auto"></div>
            <span>Polling secure ledger indices...</span>
          </div>
        ) : logs.length === 0 ? (
          <div className="py-16 text-center text-console-muted font-mono text-xs italic">
            No secure compliance records found matching active query filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse" role="grid">
              <thead>
                <tr className="bg-console-header-bg border-b border-console-border text-console-muted text-[10px] font-mono uppercase tracking-wider">
                  <th className="py-3 px-4 w-10"></th>
                  <th className="py-3 px-4">Ledger Time</th>
                  <th className="py-3 px-4">Operator/Actor ID</th>
                  <th className="py-3 px-4">Event Class</th>
                  <th className="py-3 px-4">Entity Class</th>
                  <th className="py-3 px-4">Entity Identifier</th>
                  <th className="py-3 px-4">Compliance Narrative Summary</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-console-border">
                {logs.map((item) => {
                  const isExpanded = expandedLogIds.has(item.id);
                  const isSelf = item.actor === "system" || item.actor === "autonomous-engine";
                  
                  return (
                    <React.Fragment key={item.id}>
                      {/* Main Record Row */}
                      <tr 
                        onClick={() => toggleExpand(item.id)}
                        className={`group transition-colors hover:bg-console-border-heavy/20 cursor-pointer ${
                          isExpanded ? "bg-console-accent-dim" : ""
                        }`}
                        role="row"
                      >
                        <td className="py-3 px-4 text-center">
                          <button 
                            className="text-console-muted group-hover:text-console-text transition-colors cursor-pointer"
                            aria-label={isExpanded ? "Collapse ledger details" : "Expand ledger details"}
                          >
                            {isExpanded ? (
                              <ChevronDown className="w-4 h-4 text-console-positive" />
                            ) : (
                              <ChevronRight className="w-4 h-4" />
                            )}
                          </button>
                        </td>
                        <td className="py-3 px-4 font-mono text-[11px] text-console-muted whitespace-nowrap">
                          {new Date(item.timestamp).toLocaleString()}
                        </td>
                        <td className="py-3 px-4">
                          <span className={`font-mono text-xs font-bold ${
                            isSelf ? "text-console-positive" : "text-console-accent"
                          }`}>
                            {item.actor}
                          </span>
                        </td>
                        <td className="py-3 px-4">
                          <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-console-bg text-console-text font-semibold border border-console-border uppercase">
                            {item.event}
                          </span>
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-console-text">
                          {item.entityType || "System"}
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-console-muted">
                          {item.entityId || item.entity}
                        </td>
                        <td className="py-3 px-4 font-sans text-xs text-console-text max-w-sm truncate" title={item.detail}>
                          {item.detail}
                        </td>
                      </tr>

                      {/* Expanded JSON Detail Row */}
                      {isExpanded && (
                        <tr className="bg-console-bg/50" id={`expanded-details-${item.id}`}>
                          <td colSpan={7} className="py-4 px-6">
                            <div className="space-y-3 bg-console-input-bg border border-console-border rounded p-4 shadow-inner">
                              
                              <div className="flex items-center justify-between text-xs font-mono border-b border-console-border pb-2">
                                <span className="text-console-muted flex items-center gap-1.5">
                                  <Shield className="w-4 h-4 text-console-positive" />
                                  SECURE LEDGER COMPLIANCE METADATA (JSON)
                                </span>
                                
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleCopyJson(item.id, item.detailJson || item);
                                  }}
                                  className="flex items-center gap-1 px-2.5 py-1 bg-console-bg hover:bg-console-border border border-console-border rounded text-console-text transition-colors cursor-pointer"
                                  title="Copy raw JSON parameters to clipboard"
                                >
                                  {copiedLogId === item.id ? (
                                    <>
                                      <Check className="w-3.5 h-3.5 text-console-positive" />
                                      <span className="text-console-positive">Copied!</span>
                                    </>
                                  ) : (
                                    <>
                                      <Copy className="w-3.5 h-3.5" />
                                      <span>Copy Parameters</span>
                                    </>
                                  )}
                                </button>
                              </div>

                              <div className="text-left">
                                <pre className="text-[11px] font-mono leading-relaxed overflow-x-auto text-cyan-500 bg-console-code-bg p-4 rounded border border-console-border max-h-80 select-text">
                                  {JSON.stringify(item.detailJson || {
                                    log_id: item.id,
                                    timestamp: item.timestamp,
                                    actor: item.actor,
                                    event: item.event,
                                    entity_type: item.entityType || "System",
                                    entity_id: item.entityId || item.entity,
                                    compliance_narrative: item.detail
                                  }, null, 2)}
                                </pre>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {/* Cryptographic Sealed Warning Footer */}
        <div className="p-3 bg-console-header-bg/80 border-t border-console-border text-[11px] font-sans text-console-muted flex gap-2 items-center">
          <Shield className="w-4 h-4 text-console-positive shrink-0" />
          <p>
            Cryptographically sealed compliance database: Any modification of audit trail indices will trigger immediate security exceptions and decouple SENTINELX local agents from cluster coordinators.
          </p>
        </div>
      </div>
    </div>
  );
}
