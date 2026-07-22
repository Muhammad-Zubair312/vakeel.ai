"use client";

import { AlertTriangle } from "lucide-react";
import { ConfidenceBadge } from "@/components/shared/confidence-badge";
import { Disclosure } from "@/components/shared/disclosure";
import { LoadingDots } from "@/components/shared/loading-dots";
import { SkeletonCard } from "@/components/shared/skeleton-card";
import type { ResearchResult } from "@/lib/types";

export interface StreamingAnswerProps {
  streamedText: string;
  isStreaming: boolean;
  result: ResearchResult | null;
}

export function StreamingAnswer({ streamedText, isStreaming, result }: StreamingAnswerProps) {
  if (!streamedText && !isStreaming) return null;

  if (isStreaming && !streamedText) {
    return (
      <div className="space-y-3">
        <div className="flex items-center gap-2 text-sm text-muted-foreground">
          <LoadingDots />
          Researching…
        </div>
        <SkeletonCard />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <p className="text-justify text-[16px] leading-relaxed text-foreground">
        {streamedText}
        {isStreaming && (
          <span className="ml-0.5 inline-block h-4 w-[2px] translate-y-0.5 animate-stream-blink bg-primary" />
        )}
      </p>

      {result && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <ConfidenceBadge confidence={result.confidence} />

            {result.freshness_warning && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-warning/30 bg-warning/10 px-2.5 py-1 text-xs font-medium text-warning">
                <AlertTriangle className="h-3 w-3" />
                {result.freshness_warning}
              </span>
            )}
          </div>

          <Disclosure label="Disclaimer" defaultOpen>
            <p className="text-xs leading-relaxed text-muted-foreground">{result.disclaimer}</p>
          </Disclosure>
        </>
      )}
    </div>
  );
}
