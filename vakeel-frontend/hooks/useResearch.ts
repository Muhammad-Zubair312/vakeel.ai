"use client";

import * as React from "react";
import { useSession } from "next-auth/react";
import { toast } from "sonner";
import { useResearchStream } from "@/hooks/useStream";
import { useResearchStore } from "@/lib/store";
import type { QueryType, ResearchQuery } from "@/lib/types";

export function useResearch() {
  const { data: session } = useSession();
  const { start } = useResearchStream();

  const activeQuery = useResearchStore((s) => s.activeQuery);
  const isStreaming = useResearchStore((s) => s.isStreaming);
  const streamedAnswer = useResearchStore((s) => s.streamedAnswer);
  const result = useResearchStore((s) => s.result);
  const contextGraph = useResearchStore((s) => s.contextGraph);

  const setActiveQuery = useResearchStore((s) => s.setActiveQuery);
  const resetStreamedAnswer = useResearchStore((s) => s.resetStreamedAnswer);
  const appendStreamedAnswer = useResearchStore((s) => s.appendStreamedAnswer);
  const setIsStreaming = useResearchStore((s) => s.setIsStreaming);
  const completeQuery = useResearchStore((s) => s.completeQuery);

  const stopRef = React.useRef<(() => void) | null>(null);

  const submit = React.useCallback(
    (query: string, queryType: QueryType) => {
      stopRef.current?.();

      const researchQuery: ResearchQuery = {
        id: `q_${Date.now()}`,
        query,
        status: "streaming",
        created_at: new Date().toISOString(),
        firm_id: session?.firm_id ?? "unknown-firm",
        query_type: queryType,
      };

      resetStreamedAnswer();
      setActiveQuery(researchQuery);
      setIsStreaming(true);

      stopRef.current = start(query, queryType, session?.access_token, {
        onToken: (chunk) => appendStreamedAnswer(chunk),
        onComplete: (completedResult, graph) => {
          setIsStreaming(false);
          completeQuery({ ...researchQuery, status: "completed" }, completedResult, graph);
        },
        onError: (message) => {
          setIsStreaming(false);
          setActiveQuery({ ...researchQuery, status: "failed" });
          toast.error("Research query failed", { description: message });
        },
      });
    },
    [
      start,
      session,
      resetStreamedAnswer,
      setActiveQuery,
      setIsStreaming,
      appendStreamedAnswer,
      completeQuery,
    ]
  );

  React.useEffect(() => {
    return () => stopRef.current?.();
  }, []);

  return { submit, activeQuery, isStreaming, streamedAnswer, result, contextGraph };
}