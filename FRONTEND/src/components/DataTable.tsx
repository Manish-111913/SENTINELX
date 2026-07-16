/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useState, useMemo } from "react";
import { ChevronDown, ChevronUp, ChevronsLeft, ChevronsRight, Search, SlidersHorizontal } from "lucide-react";

export interface Column<T> {
  key: string;
  label: string;
  sortable?: boolean;
  render?: (item: T) => React.ReactNode;
}

interface DataTableProps<T> {
  columns: Column<T>[];
  data: T[];
  searchPlaceholder?: string;
  searchKey?: keyof T;
  filterComponent?: (items: T[]) => T[];
  onRowClick?: (item: T) => void;
  selectedRowId?: string;
  rowIdKey?: keyof T;
  itemsPerPage?: number;
}

export function DataTable<T extends Record<string, any>>({
  columns,
  data,
  searchPlaceholder = "Search records...",
  searchKey,
  filterComponent,
  onRowClick,
  selectedRowId,
  rowIdKey = "id" as keyof T,
  itemsPerPage = 10
}: DataTableProps<T>) {
  // States
  const [searchTerm, setSearchTerm] = useState("");
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: "asc" | "desc" } | null>(null);
  const [currentPage, setCurrentPage] = useState(1);

  // 1. Filter
  const filteredData = useMemo(() => {
    let result = [...data];

    // Search filter
    if (searchTerm && searchKey) {
      result = result.filter(item => {
        const val = item[searchKey];
        if (val === undefined || val === null) return false;
        return String(val).toLowerCase().includes(searchTerm.toLowerCase());
      });
    }

    // Custom filtering
    if (filterComponent) {
      result = filterComponent(result);
    }

    return result;
  }, [data, searchTerm, searchKey, filterComponent]);

  // 2. Sort
  const sortedData = useMemo(() => {
    const result = [...filteredData];
    if (sortConfig) {
      result.sort((a, b) => {
        let valA = a[sortConfig.key];
        let valB = b[sortConfig.key];

        // String conversions or comparisons
        if (typeof valA === "string") valA = valA.toLowerCase();
        if (typeof valB === "string") valB = valB.toLowerCase();

        if (valA < valB) return sortConfig.direction === "asc" ? -1 : 1;
        if (valA > valB) return sortConfig.direction === "asc" ? 1 : -1;
        return 0;
      });
    }
    return result;
  }, [filteredData, sortConfig]);

  // 3. Paginate
  const totalPages = Math.max(1, Math.ceil(sortedData.length / itemsPerPage));
  const paginatedData = useMemo(() => {
    const startIndex = (currentPage - 1) * itemsPerPage;
    return sortedData.slice(startIndex, startIndex + itemsPerPage);
  }, [sortedData, currentPage, itemsPerPage]);

  const handleSort = (key: string, sortable?: boolean) => {
    if (!sortable) return;
    let direction: "asc" | "desc" = "asc";
    if (sortConfig && sortConfig.key === key && sortConfig.direction === "asc") {
      direction = "desc";
    }
    setSortConfig({ key, direction });
    setCurrentPage(1);
  };

  const setPageSafe = (page: number) => {
    const target = Math.max(1, Math.min(totalPages, page));
    setCurrentPage(target);
  };

  return (
    <div className="flex flex-col h-full" id="datatable-container">
      {/* Top Search Controls */}
      {searchKey && (
        <div className="flex flex-col sm:flex-row gap-3 items-center justify-between p-3.5 bg-console-panel border-b border-console-border" id="datatable-search-bar">
          <div className="relative w-full sm:max-w-xs">
            <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none">
              <Search className="h-4 w-4 text-console-muted" />
            </span>
            <input
              type="text"
              value={searchTerm}
              onChange={e => {
                setSearchTerm(e.target.value);
                setCurrentPage(1);
              }}
              className="w-full pl-9 pr-4 py-1.5 bg-console-input-bg border border-console-border rounded text-sm text-console-text placeholder-console-muted focus:outline-none focus:ring-1 focus:ring-console-accent"
              placeholder={searchPlaceholder}
              aria-label={searchPlaceholder}
            />
          </div>
          <div className="flex items-center gap-1.5 text-xs text-console-muted font-mono">
            <SlidersHorizontal className="w-3.5 h-3.5" />
            <span>Showing {sortedData.length} records</span>
          </div>
        </div>
      )}

      {/* Responsive Wrapper */}
      <div className="overflow-x-auto grow" id="datatable-scroll-wrapper">
        <table className="w-full text-left border-collapse" role="grid">
          <thead>
            <tr className="bg-console-header-bg border-b border-console-border text-console-muted text-[10px] font-mono uppercase tracking-wider">
              {columns.map(col => (
                <th
                  key={col.key}
                  onClick={() => handleSort(col.key, col.sortable)}
                  className={`py-3 px-4 ${col.sortable ? "cursor-pointer select-none hover:text-console-text transition-colors" : ""}`}
                  role="columnheader"
                  aria-sort={
                    sortConfig?.key === col.key
                      ? sortConfig.direction === "asc"
                        ? "ascending"
                        : "descending"
                      : "none"
                  }
                >
                  <div className="flex items-center gap-1">
                    <span>{col.label}</span>
                    {col.sortable && (
                      <span className="text-[10px]">
                        {sortConfig?.key === col.key ? (
                          sortConfig.direction === "asc" ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />
                        ) : (
                          <div className="opacity-30">
                            <ChevronUp className="w-2.5 h-2.5 -mb-1" />
                            <ChevronDown className="w-2.5 h-2.5" />
                          </div>
                        )}
                      </span>
                    )}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-console-border">
            {paginatedData.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="py-12 text-center text-console-muted text-sm italic">
                  No matching records found.
                </td>
              </tr>
            ) : (
              paginatedData.map((item, rowIdx) => {
                const isSelected = selectedRowId && item[rowIdKey] === selectedRowId;
                return (
                  <tr
                    key={item[rowIdKey] || rowIdx}
                    onClick={() => onRowClick && onRowClick(item)}
                    className={`group transition-colors ${onRowClick ? "cursor-pointer hover:bg-console-border-heavy/20" : ""} ${
                      isSelected ? "bg-console-accent-dim border-l-2 border-l-console-accent" : ""
                    }`}
                    role="row"
                    tabIndex={onRowClick ? 0 : undefined}
                    aria-selected={isSelected ? "true" : "false"}
                    onKeyDown={e => {
                      if (e.key === "Enter" || e.key === " ") {
                        e.preventDefault();
                        onRowClick && onRowClick(item);
                      }
                    }}
                  >
                    {columns.map(col => (
                      <td key={col.key} className="py-2.5 px-4 text-xs text-console-text font-sans">
                        {col.render ? col.render(item) : item[col.key]}
                      </td>
                    ))}
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Pagination Controls */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between p-3 bg-console-panel border-t border-console-border" id="datatable-pagination">
          <span className="text-[11px] font-mono text-console-muted">
            Page {currentPage} of {totalPages}
          </span>
          <div className="flex items-center gap-1">
            <button
              onClick={() => setPageSafe(1)}
              disabled={currentPage === 1}
              className="p-1.5 rounded bg-console-input-bg border border-console-border text-console-muted hover:text-console-text disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
              aria-label="First page"
            >
              <ChevronsLeft className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setPageSafe(currentPage - 1)}
              disabled={currentPage === 1}
              className="px-2.5 py-1.5 rounded bg-console-input-bg border border-console-border text-xs font-mono text-console-muted hover:text-console-text disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
              aria-label="Previous page"
            >
              PREV
            </button>
            <button
              onClick={() => setPageSafe(currentPage + 1)}
              disabled={currentPage === totalPages}
              className="px-2.5 py-1.5 rounded bg-console-input-bg border border-console-border text-xs font-mono text-console-muted hover:text-console-text disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
              aria-label="Next page"
            >
              NEXT
            </button>
            <button
              onClick={() => setPageSafe(totalPages)}
              disabled={currentPage === totalPages}
              className="p-1.5 rounded bg-console-input-bg border border-console-border text-console-muted hover:text-console-text disabled:opacity-30 disabled:cursor-not-allowed transition-colors"
              aria-label="Last page"
            >
              <ChevronsRight className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
