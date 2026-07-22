"use client";

import Link from "next/link";
import { motion, AnimatePresence, useReducedMotion } from "framer-motion";
import { X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ConfidenceBadge } from "@/components/shared/confidence-badge";
import { useResearchStore, useUIStore } from "@/lib/store";

function relativeTime(iso: string) {
  const diffMs = Date.now() - new Date(iso).getTime();
  const minutes = Math.round(diffMs / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  return `${Math.round(hours / 24)}d ago`;
}

export function HistoryPanel() {
  const open = useUIStore((s) => s.historyPanelOpen);
  const setOpen = useUIStore((s) => s.setHistoryPanelOpen);
  const history = useResearchStore((s) => s.history);
  const resultsByQueryId = useResearchStore((s) => s.resultsByQueryId);
  const loadFromHistory = useResearchStore((s) => s.loadFromHistory);
  const prefersReducedMotion = useReducedMotion();

  return (
    <AnimatePresence initial={false}>
      {open && (
        <motion.aside
          initial={prefersReducedMotion ? undefined : { width: 0, opacity: 0 }}
          animate={prefersReducedMotion ? undefined : { width: 280, opacity: 1 }}
          exit={prefersReducedMotion ? undefined : { width: 0, opacity: 0 }}
          transition={{ duration: 0.2, ease: "easeOut" }}
          className="shrink-0 overflow-hidden border-l border-border bg-surface"
        >
          <div className="flex h-full w-[280px] flex-col">
            <div className="flex items-center justify-between border-b border-border px-4 py-3">
              <h2 className="text-sm font-semibold text-foreground">Recent queries</h2>
              <Button
                variant="ghost"
                size="icon"
                className="h-7 w-7"
                onClick={() => setOpen(false)}
                aria-label="Close history panel"
              >
                <X className="h-3.5 w-3.5" />
              </Button>
            </div>

            <div className="flex-1 space-y-1 overflow-y-auto p-2">
              {history.length === 0 && (
                <p className="p-3 text-xs text-muted-foreground">
                  Your research queries will show up here as you go.
                </p>
              )}

              {history.slice(0, 10).map((query) => {
                const confidence = resultsByQueryId[query.id]?.confidence;
                return (
                  <button
                    key={query.id}
                    type="button"
                    onClick={() => loadFromHistory(query.id)}
                    className="flex w-full flex-col gap-1 rounded-md px-3 py-2 text-left transition-colors hover:bg-surface-hover"
                  >
                    <span className="line-clamp-2 text-xs text-foreground">{query.query}</span>
                    <span className="flex items-center gap-2 text-[11px] text-muted-foreground">
                      {relativeTime(query.created_at)}
                      {confidence !== undefined && (
                        <ConfidenceBadge confidence={confidence} variant="inline" />
                      )}
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="border-t border-border p-3">
              <Button variant="ghost" size="sm" className="w-full" asChild>
                <Link href="/history">View all history</Link>
              </Button>
            </div>
          </div>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}
