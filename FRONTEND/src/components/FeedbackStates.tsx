/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React from "react";
import { AlertCircle, Box, RefreshCw } from "lucide-react";

interface EmptyStateProps {
  title?: string;
  description: string;
  actionButton?: React.ReactNode;
}

export function EmptyState({ title = "No Records Found", description, actionButton }: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-14 px-6 text-center bg-console-panel border border-[#253346] rounded-md" id="empty-state">
      <div className="p-3 bg-[#0F1620] border border-[#253346] rounded-full text-console-muted mb-4">
        <Box className="w-6 h-6" />
      </div>
      <h3 className="font-display font-semibold text-console-text text-sm uppercase tracking-wider">{title}</h3>
      <p className="text-console-muted text-xs max-w-sm mt-1.5 leading-relaxed">{description}</p>
      {actionButton && <div className="mt-4">{actionButton}</div>}
    </div>
  );
}

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ title = "Database Query Exception", message, onRetry }: ErrorStateProps) {
  return (
    <div className="flex flex-col items-center justify-center py-12 px-6 text-center bg-[#251315] border border-[#5a1b1b] rounded-md" id="error-state">
      <div className="p-3 bg-[#13090a] border border-[#5a1b1b] rounded-full text-console-critical mb-4">
        <AlertCircle className="w-6 h-6" />
      </div>
      <h3 className="font-display font-semibold text-console-critical text-sm uppercase tracking-wider">{title}</h3>
      <p className="text-console-text text-xs max-w-sm mt-1.5 leading-relaxed font-mono">{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-5 flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#13090a] hover:bg-[#251315] border border-[#5a1b1b] text-xs font-mono text-console-critical uppercase tracking-wider transition-colors focus:ring-1 focus:ring-console-critical"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Retry Operation</span>
        </button>
      )}
    </div>
  );
}
