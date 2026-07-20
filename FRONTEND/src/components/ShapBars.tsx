/**
 * @license
 * SPDX-License-Identifier: Apache-2.0
 */

import React from "react";
import { TopFeature } from "../api";

interface ShapBarsProps {
  features: TopFeature[];
  maxVal?: number; // scale factor
}

export function ShapBars({ features, maxVal }: ShapBarsProps) {
  // Find maximum absolute contribution for scaling
  const maxContribution = maxVal || Math.max(
    ...features.map(f => Math.abs(f.contribution)),
    0.1 // avoid division by zero
  );

  return (
    <div className="space-y-3" id="shap-bars-container">
      <div className="flex justify-between items-center text-[10px] uppercase font-mono text-console-muted tracking-wider border-b border-[#253346] pb-1.5">
        <span>Feature & Value</span>
        <div className="flex gap-20">
          <span className="text-[#3FB950]">- Contrib (Saves)</span>
          <span className="text-[#4C8DFF]">+ Contrib (Threatens)</span>
        </div>
      </div>
      <div className="space-y-2.5">
        {features.map((item, idx) => {
          const isPositive = item.contribution >= 0;
          const absPercentage = Math.min(100, Math.round((Math.abs(item.contribution) / maxContribution) * 100));

          return (
            <div 
              key={idx} 
              className="grid grid-cols-1 md:grid-cols-12 gap-2 items-center text-xs border-b border-[#182230]/50 pb-2 last:border-b-0"
              id={`shap-row-${idx}`}
            >
              {/* Feature info */}
              <div className="md:col-span-5 flex flex-col sm:flex-row sm:justify-between pr-2">
                <span className="font-mono text-console-text font-medium truncate" title={item.feature}>
                  {item.feature}
                </span>
                <span className="font-mono text-console-muted text-[11px] truncate mt-0.5 sm:mt-0">
                  [{item.value}]
                </span>
              </div>

              {/* Dual-sided slider */}
              <div className="md:col-span-7 flex items-center gap-2">
                <div className="relative w-full h-5 bg-[#0F1620] rounded border border-[#253346] overflow-hidden flex">
                  {/* Center line (0 point) */}
                  <div className="absolute left-1/2 top-0 bottom-0 w-[1px] bg-console-muted/30 z-10"></div>
                  
                  {/* Negative contribution bar (pushed left from center) */}
                  {!isPositive && (
                    <div className="w-1/2 flex justify-end">
                      <div 
                        style={{ width: `${absPercentage}%` }} 
                        className="h-full bg-[#1b3120] border-r-2 border-[#3FB950] transition-all duration-500"
                        title={`Negative contribution: ${item.contribution}`}
                      ></div>
                    </div>
                  )}

                  {/* Empty left gap if positive */}
                  {isPositive && <div className="w-1/2"></div>}

                  {/* Positive contribution bar (pushed right from center) */}
                  {isPositive && (
                    <div className="w-1/2 flex justify-start">
                      <div 
                        style={{ width: `${absPercentage}%` }} 
                        className="h-full bg-[#162744] border-l-2 border-[#4C8DFF] transition-all duration-500"
                        title={`Positive contribution: ${item.contribution}`}
                      ></div>
                    </div>
                  )}
                </div>

                {/* Contribution Number label */}
                <span className={`w-12 text-right font-mono text-[11px] font-bold ${
                  isPositive ? "text-[#4C8DFF]" : "text-[#3FB950]"
                }`}>
                  {isPositive ? "+" : ""}{item.contribution.toFixed(2)}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
