/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React from "react";
import { Shield, ShieldAlert, Wifi, WifiOff } from "lucide-react";

interface LiveDotProps {
  connected?: boolean;
}

export function LiveDot({ connected = true }: LiveDotProps) {
  return (
    <div className="flex items-center gap-1.5 px-2 py-1 rounded bg-[#131b26] border border-[#253346]" id="live-dot-container">
      {connected ? (
        <>
          <span className="relative flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-[#3FB950] opacity-75"></span>
            <span className="relative inline-flex rounded-full h-2 w-2 bg-[#3FB950]"></span>
          </span>
          <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider">LIVE FEED</span>
        </>
      ) : (
        <>
          <span className="h-2 w-2 rounded-full bg-console-critical"></span>
          <span className="font-mono text-[10px] text-console-muted uppercase tracking-wider">OFFLINE</span>
        </>
      )}
    </div>
  );
}

interface SafeModeIndicatorProps {
  active: boolean;
  onToggle?: () => void;
  interactive?: boolean;
}

export function SafeModeIndicator({ active, onToggle, interactive = false }: SafeModeIndicatorProps) {
  const content = (
    <div 
      className={`flex items-center gap-2 px-2.5 py-1 rounded border transition-colors ${
        active 
          ? "bg-[#182823] border-[#22442c] text-[#3FB950]" 
          : "bg-[#2c1a1a] border-[#5a2121] text-console-critical"
      } ${interactive ? "cursor-pointer hover:opacity-90" : ""}`}
      onClick={interactive ? onToggle : undefined}
      id="safe-mode-indicator"
      role={interactive ? "button" : "status"}
      aria-label={active ? "Safe mode is active" : "Safe mode is bypassed"}
    >
      {active ? (
        <>
          <Shield className="w-3.5 h-3.5" />
          <span className="font-sans font-semibold text-[11px] tracking-wider uppercase">SAFE MODE ACTIVE</span>
        </>
      ) : (
        <>
          <ShieldAlert className="w-3.5 h-3.5 animate-pulse" />
          <span className="font-sans font-semibold text-[11px] tracking-wider uppercase">AUTONOMY BYPASS</span>
        </>
      )}
    </div>
  );

  return content;
}
