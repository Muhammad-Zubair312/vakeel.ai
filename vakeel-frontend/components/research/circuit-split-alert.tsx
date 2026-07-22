"use client";

import * as React from "react";
import { ChevronDown, GitFork } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Citation, CircuitSplit } from "@/lib/types";

export interface CircuitSplitAlertProps {
  circuitSplit: CircuitSplit;
  citations: Citation[];
}

export function CircuitSplitAlert({ circuitSplit, citations }: CircuitSplitAlertProps) {
  const [expanded, setExpanded] = React.useState(false);

  if (!circuitSplit.exists) return null;

  const broadLabel = circuitSplit.circuits.broad.join(", ");
  const narrowLabel = circuitSplit.circuits.narrow.join(", ");

  const isInCircuits = (court: string, circuits: string[]) =>
    circuits.some((circuit) => court.toLowerCase().includes(circuit.split(" ")[0].toLowerCase()));

  const broadCases = citations.filter((c) => isInCircuits(c.court, circuitSplit.circuits.broad));
  const narrowCases = citations.filter((c) => isInCircuits(c.court, circuitSplit.circuits.narrow));

  return (
    <div className="rounded-lg border border-warning/30 bg-warning/10 p-4">
      <div className="flex items-start gap-3">
        <GitFork className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium text-foreground">
            Circuit split detected: {broadLabel} takes broad view; {narrowLabel} takes narrow view
          </p>
          {circuitSplit.client_jurisdiction_note && (
            <p className="mt-1 text-xs text-muted-foreground">
              Your client&rsquo;s jurisdiction: {circuitSplit.client_jurisdiction_note}
            </p>
          )}

          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="mt-2 flex items-center gap-1 text-xs font-medium text-warning hover:underline"
            aria-expanded={expanded}
          >
            {expanded ? "Hide" : "Show"} both circuit positions
            <ChevronDown className={cn("h-3 w-3 transition-transform", expanded && "rotate-180")} />
          </button>

          {expanded && (
            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-md border border-border bg-background p-3">
                <p className="text-xs font-semibold text-foreground">{broadLabel} &mdash; broad view</p>
                <ul className="mt-1.5 space-y-1">
                  {broadCases.map((c) => (
                    <li key={c.citation_string} className="font-mono-citation text-[11px] text-muted-foreground">
                      {c.citation_string}
                    </li>
                  ))}
                </ul>
              </div>
              <div className="rounded-md border border-border bg-background p-3">
                <p className="text-xs font-semibold text-foreground">{narrowLabel} &mdash; narrow view</p>
                <ul className="mt-1.5 space-y-1">
                  {narrowCases.length > 0 ? (
                    narrowCases.map((c) => (
                      <li key={c.citation_string} className="font-mono-citation text-[11px] text-muted-foreground">
                        {c.citation_string}
                      </li>
                    ))
                  ) : (
                    <li className="text-[11px] text-muted-foreground">No indexed opinion yet — position noted in dicta.</li>
                  )}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
