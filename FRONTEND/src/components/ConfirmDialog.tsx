/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React, { useEffect } from "react";
import { AlertCircle, X } from "lucide-react";

interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  description: string;
  children?: React.ReactNode;
  confirmText?: string;
  cancelText?: string;
  onConfirm: () => void;
  onCancel: () => void;
  isDestructive?: boolean;
  confirmDisabled?: boolean;
}

export function ConfirmDialog({
  isOpen,
  title,
  description,
  children,
  confirmText = "Confirm",
  cancelText = "Cancel",
  onConfirm,
  onCancel,
  isDestructive = false,
  confirmDisabled = false
}: ConfirmDialogProps) {
  // ESC key to close
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && isOpen) {
        onCancel();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onCancel]);

  if (!isOpen) return null;

  return (
    <div 
      className="fixed inset-0 z-[100] flex items-center justify-center p-4 bg-black/60 backdrop-blur-xs transition-opacity"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      id="confirm-dialog-overlay"
    >
      <div 
        className="w-full max-w-md bg-console-panel border border-[#253346] rounded-md shadow-2xl overflow-hidden"
        onClick={e => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-center justify-between p-4 bg-[#121a25] border-b border-[#253346]">
          <div className="flex items-center gap-2">
            <AlertCircle className={`w-4 h-4 ${isDestructive ? "text-console-critical" : "text-[#4C8DFF]"}`} />
            <h2 id="confirm-dialog-title" className="font-display font-bold text-console-text text-sm uppercase tracking-wider">
              {title}
            </h2>
          </div>
          <button 
            onClick={onCancel}
            className="p-1 rounded text-console-muted hover:text-console-text hover:bg-[#0F1620]/50 transition-colors"
            aria-label="Close dialog"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content */}
        <div className="p-5 space-y-4">
          <p className="font-sans text-xs text-console-muted leading-relaxed">
            {description}
          </p>
          {children && <div className="text-xs">{children}</div>}
        </div>

        {/* Actions */}
        <div className="flex items-center justify-end gap-2 px-5 py-3.5 bg-[#121a25]/60 border-t border-[#253346]">
          <button
            type="button"
            onClick={onCancel}
            className="px-3.5 py-1.5 rounded bg-[#0F1620] border border-[#253346] font-mono text-[11px] font-bold text-console-muted uppercase tracking-wider hover:text-console-text hover:border-console-muted transition-all"
          >
            {cancelText}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={confirmDisabled}
            className={`px-3.5 py-1.5 rounded font-mono text-[11px] font-bold uppercase tracking-wider text-white transition-all focus:ring-1 disabled:opacity-40 disabled:cursor-not-allowed ${
              isDestructive 
                ? "bg-[#6b2525] hover:bg-[#5a1b1b] border border-console-critical focus:ring-console-critical" 
                : "bg-[#162744] hover:bg-[#1f3761] border border-[#4C8DFF] focus:ring-[#4C8DFF]"
            }`}
          >
            {confirmText}
          </button>
        </div>
      </div>
    </div>
  );
}
