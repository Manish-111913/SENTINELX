/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect, useState } from "react";
import { api, AuditLogEntry } from "../../api";
import { ClipboardList, Shield, Filter, ChevronRight, ChevronDown, Calendar, Tag, Copy, Check, RotateCcw } from "lucide-react";
import { ErrorState } from "../FeedbackStates";

export function AuditPage() {
  const [logs, setLogs] = useState<AuditLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [uniqueEvents, setUniqueEvents] = useState<string[]>([]);
  const [eventFilter, setEventFilter] = useState("all");
  const [startTime, setStartTime] = useState("");
  const [endTime, setEndTime] = useState("");

  const [expandedLogIds, setExpandedLogIds] = useState<Set<string>>(new Set());
  const [copiedLogId, setCopiedLogId] = useState<string | null>(null);

  const loadAuditLogs = async () => {
    setLoading(true);
    try {
      const page = await api.getAuditLogs({
        eventType: eventFilter !== "all" ? eventFilter : undefined,
        from: startTime ? new Date(startTime).toISOString() : undefined,
        to: endTime ? new Date(endTime).toISOString() : undefined,
        limit: 200,
      });
      setLogs(page.items);
      setError(null);
      if (uniqueEvents.length === 0) {
        setUniqueEvents(Array.from(new Set(page.items.map((l) => l.event_type))));
      }
    } catch (e: any) {
      setError(e.message || "Couldn't load audit log.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAuditLogs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [eventFilter, startTime, endTime]);

  const toggleExpand = (id: string) => {
    setExpandedLogIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleCopyJson = (id: string, json: unknown) => {
    navigator.clipboard.writeText(JSON.stringify(json, null, 2));
    setCopiedLogId(id);
    setTimeout(() => setCopiedLogId(null), 2000);
  };

  const handleClearFilters = () => {
    setEventFilter("all");
    setStartTime("");
    setEndTime("");
  };

  if (error && !loading) {
    return (
      <div className="p-6">
        <ErrorState title="Couldn't load audit log" message={error} onRetry={loadAuditLogs} />
      </div>
    );
  }

  return (
    <div className="p-4 sm:p-6 space-y-6 font-sans text-console-text" id="audit-view-main">
      <div>
        <h1 className="font-display font-black text-xl sm:text-2xl tracking-wider uppercase">SENTINELX Immutable Audit Trail</h1>
        <p className="text-xs text-console-muted uppercase tracking-wide mt-0.5">
          Read-only, append-only ledger of actions, approvals, rollbacks, and config changes (SRS FR-A3)
        </p>
      </div>

      <div className="bg-console-panel border border-console-border rounded-md p-4 space-y-4 shadow-sm" id="audit-filter-board">
        <div className="flex items-center justify-between border-b border-console-border pb-2">
          <div className="flex items-center gap-1.5 text-xs font-mono text-console-positive font-bold uppercase tracking-wider">
            <Filter className="w-4 h-4" />
            <span>Filter</span>
          </div>
          <button onClick={handleClearFilters} className="flex items-center gap-1 px-2.5 py-1 bg-console-bg hover:bg-console-border border border-console-border rounded font-mono text-[10px] text-console-muted hover:text-console-text uppercase transition-colors cursor-pointer">
            <RotateCcw className="w-3 h-3" />
            <span>Reset Filters</span>
          </button>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <Tag className="w-3 h-3" />
              Event Type
            </label>
            <select value={eventFilter} onChange={(e) => setEventFilter(e.target.value)} className="w-full p-2 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive">
              <option value="all">ALL EVENTS</option>
              {uniqueEvents.map((evt) => (
                <option key={evt} value={evt}>
                  {evt}
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              Start Range
            </label>
            <input type="datetime-local" value={startTime} onChange={(e) => setStartTime(e.target.value)} className="w-full p-1.5 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive" aria-label="Start range date-time" />
          </div>

          <div className="space-y-1.5">
            <label className="block text-[10px] font-mono text-console-muted uppercase tracking-wider font-bold flex items-center gap-1">
              <Calendar className="w-3 h-3" />
              End Range
            </label>
            <input type="datetime-local" value={endTime} onChange={(e) => setEndTime(e.target.value)} className="w-full p-1.5 bg-console-input-bg border border-console-border rounded text-xs font-mono text-console-text focus:outline-none focus:ring-1 focus:ring-console-positive" aria-label="End range date-time" />
          </div>
        </div>
      </div>

      <div className="bg-console-panel border border-console-border rounded-md overflow-hidden shadow-md flex flex-col" id="audit-logs-panel">
        <div className="p-3.5 bg-console-header-bg border-b border-console-border flex items-center justify-between">
          <span className="font-display font-bold text-xs uppercase tracking-wider text-console-text flex items-center gap-1.5">
            <ClipboardList className="w-4 h-4 text-console-positive" />
            Compliance Record Ledger
          </span>
          <span className="font-mono text-[10px] text-console-muted">{logs.length} records</span>
        </div>

        {loading ? (
          <div className="p-12 text-center text-console-muted font-mono text-xs space-y-2">
            <div className="w-6 h-6 border-2 border-console-positive border-t-transparent rounded-full animate-spin mx-auto"></div>
            <span>Loading ledger...</span>
          </div>
        ) : logs.length === 0 ? (
          <div className="py-16 text-center text-console-muted font-mono text-xs italic">No audit records found matching active query filters.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse" role="grid">
              <thead>
                <tr className="bg-console-header-bg border-b border-console-border text-console-muted text-[10px] font-mono uppercase tracking-wider">
                  <th className="py-3 px-4 w-10"></th>
                  <th className="py-3 px-4">Time</th>
                  <th className="py-3 px-4">Actor</th>
                  <th className="py-3 px-4">Event</th>
                  <th className="py-3 px-4">Entity Type</th>
                  <th className="py-3 px-4">Entity ID</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-console-border">
                {logs.map((item) => {
                  const isExpanded = expandedLogIds.has(item.id);
                  return (
                    <React.Fragment key={item.id}>
                      <tr onClick={() => toggleExpand(item.id)} className={`group transition-colors hover:bg-console-border-heavy/20 cursor-pointer ${isExpanded ? "bg-console-accent-dim" : ""}`} role="row">
                        <td className="py-3 px-4 text-center">
                          <button className="text-console-muted group-hover:text-console-text transition-colors cursor-pointer" aria-label={isExpanded ? "Collapse" : "Expand"}>
                            {isExpanded ? <ChevronDown className="w-4 h-4 text-console-positive" /> : <ChevronRight className="w-4 h-4" />}
                          </button>
                        </td>
                        <td className="py-3 px-4 font-mono text-[11px] text-console-muted whitespace-nowrap">{new Date(item.ts).toLocaleString()}</td>
                        <td className="py-3 px-4">
                          <span className={`font-mono text-xs font-bold ${item.actor_id ? "text-console-accent" : "text-console-positive"}`}>{item.actor_id ? item.actor_id.slice(0, 8) : "system"}</span>
                        </td>
                        <td className="py-3 px-4">
                          <span className="font-mono text-[11px] px-1.5 py-0.5 rounded bg-console-bg text-console-text font-semibold border border-console-border uppercase">{item.event_type.replace(/_/g, " ")}</span>
                        </td>
                        <td className="py-3 px-4 font-mono text-xs text-console-text">{item.entity_type}</td>
                        <td className="py-3 px-4 font-mono text-xs text-console-muted">{item.entity_id ? item.entity_id.slice(0, 8) : "—"}</td>
                      </tr>

                      {isExpanded && (
                        <tr className="bg-console-bg/50" id={`expanded-details-${item.id}`}>
                          <td colSpan={6} className="py-4 px-6">
                            <div className="space-y-3 bg-console-input-bg border border-console-border rounded p-4 shadow-inner">
                              <div className="flex items-center justify-between text-xs font-mono border-b border-console-border pb-2">
                                <span className="text-console-muted flex items-center gap-1.5">
                                  <Shield className="w-4 h-4 text-console-positive" />
                                  DETAIL (JSON)
                                </span>
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleCopyJson(item.id, item.detail_json ?? {});
                                  }}
                                  className="flex items-center gap-1 px-2.5 py-1 bg-console-bg hover:bg-console-border border border-console-border rounded text-console-text transition-colors cursor-pointer"
                                >
                                  {copiedLogId === item.id ? (
                                    <>
                                      <Check className="w-3.5 h-3.5 text-console-positive" />
                                      <span className="text-console-positive">Copied!</span>
                                    </>
                                  ) : (
                                    <>
                                      <Copy className="w-3.5 h-3.5" />
                                      <span>Copy</span>
                                    </>
                                  )}
                                </button>
                              </div>
                              <pre className="text-[11px] font-mono leading-relaxed overflow-x-auto text-cyan-500 bg-console-code-bg p-4 rounded border border-console-border max-h-80 select-text">
                                {JSON.stringify(item.detail_json ?? { note: "no detail recorded for this event" }, null, 2)}
                              </pre>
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

        <div className="p-3 bg-console-header-bg/80 border-t border-console-border text-[11px] font-sans text-console-muted flex gap-2 items-center">
          <Shield className="w-4 h-4 text-console-positive shrink-0" />
          <p>Append-only: no update or delete route exists for this table (SRS NFR-4).</p>
        </div>
      </div>
    </div>
  );
}
