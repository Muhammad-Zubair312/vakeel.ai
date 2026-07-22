"use client";

import dynamic from "next/dynamic";
import { PanelRight } from "lucide-react";
import { Button } from "@/components/ui/button";
import { QueryInput } from "@/components/research/query-input";
import type { QueryType } from "@/lib/types";
import { StreamingAnswer } from "@/components/research/streaming-answer";
import { CitationList } from "@/components/research/citation-list";
import { CircuitSplitAlert } from "@/components/research/circuit-split-alert";
import { ReasoningChain } from "@/components/research/reasoning-chain";
import { HistoryPanel } from "@/components/research/history-panel";
import { EmptyState } from "@/components/research/empty-state";
import { useResearch } from "@/hooks/useResearch";
import { useUIStore } from "@/lib/store";

// D3 (context-graph.tsx's whole reason for existing) is heavy and only
// ever renders once a query has produced a graph — code-split it out of
// the research page's initial bundle instead of shipping it to everyone
// who never opens the graph panel. ssr:false because D3 measures/mutates
// real DOM nodes directly, which doesn't exist during server rendering.
const ContextGraph = dynamic(
  () => import("@/components/graph/context-graph").then((m) => m.ContextGraph),
  { ssr: false }
);

export function ResearchPageClient() {
  const { submit, activeQuery, isStreaming, streamedAnswer, result, contextGraph } = useResearch();
  const toggleHistoryPanel = useUIStore((s) => s.toggleHistoryPanel);

  const hasQuery = Boolean(streamedAnswer || isStreaming);

  function handleSubmit(query: string, queryType: QueryType) {
    submit(query, queryType);
  }

  return (
    <div className="flex h-full min-h-0">
      <div className="flex min-w-0 flex-1 flex-col gap-6">
        <div className="shrink-0">
          <QueryInput onSubmit={handleSubmit} isLoading={isStreaming} />
        </div>

        <div className="flex min-h-0 flex-1 flex-col">
          <div className="mb-2 flex justify-end">
            <Button
              variant="ghost"
              size="icon"
              className="h-7 w-7 text-muted-foreground"
              onClick={toggleHistoryPanel}
              aria-label="Toggle history panel"
            >
              <PanelRight className="h-4 w-4" />
            </Button>
          </div>

          <div className="flex-1 overflow-y-auto pb-6">
            {!hasQuery ? (
              <EmptyState onSelectExample={(query) => submit(query, "All")} />
            ) : (
              <div className="mx-auto max-w-3xl space-y-6">
                <StreamingAnswer
                  streamedText={streamedAnswer}
                  isStreaming={isStreaming}
                  result={result}
                />

                {result?.circuit_split && (
                  <CircuitSplitAlert
                    circuitSplit={result.circuit_split}
                    citations={result.citations}
                  />
                )}

                {result && (
                  <CitationList
                    citations={result.citations}
                    visaCategory={activeQuery?.query_type ?? null}
                  />
                )}

                {result && <ReasoningChain steps={result.reasoning_chain} />}

                {contextGraph && <ContextGraph graph={contextGraph} />}
              </div>
            )}
          </div>
        </div>
      </div>

      <HistoryPanel />
    </div>
  );
}
