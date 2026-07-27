"use client";

import { motion, useReducedMotion } from "framer-motion";
import { Bookmark, BookmarkCheck, CheckCircle2, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CourtBadge } from "@/components/shared/court-badge";
import type { Citation, QueryType } from "@/lib/types";
import { useCitationsStore } from "@/lib/store";
import { toast } from "sonner";

export interface CitationListProps {
  citations: Citation[];
  visaCategory?: QueryType | null;
}

export function CitationList({ citations, visaCategory = null }: CitationListProps) {
  if (citations.length === 0) return null;

  return (
    <div>
      <h3 className="mb-3 text-sm font-semibold text-foreground">
        Citations ({citations.length})
      </h3>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {citations.map((citation, i) => (
          <CitationCard key={citation.citation_string} citation={citation} index={i} visaCategory={visaCategory} />
        ))}
      </div>
    </div>
  );
}

interface CitationCardProps {
  citation: Citation;
  index: number;
  visaCategory: QueryType | null;
}

function CitationCard({ citation, index, visaCategory }: CitationCardProps) {
  const addCitation = useCitationsStore((s) => s.addCitation);
  const isSaved = useCitationsStore((s) =>
    s.saved.some((c) => c.citation_string === citation.citation_string)
  );
  const prefersReducedMotion = useReducedMotion();

  return (
    <motion.div
      initial={prefersReducedMotion ? undefined : { opacity: 0, y: 12 }}
      animate={prefersReducedMotion ? undefined : { opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: index * 0.08, ease: "easeOut" }}
      className="flex flex-col gap-2 rounded-lg border border-border bg-surface p-4"
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-bold text-foreground">{citation.case_name}</p>
        {citation.url ? (
          <a
            href={citation.url}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Open ${citation.case_name} on CourtListener`}
            className="shrink-0 text-muted-foreground transition-colors hover:text-foreground"
          >
            <ExternalLink className="h-4 w-4" />
          </a>
        ) : (
          <a
            href={`https://www.courtlistener.com/?q=${encodeURIComponent(citation.case_name)}`}
            target="_blank"
            rel="noopener noreferrer"
            aria-label={`Search ${citation.case_name} on CourtListener`}
            title="Search on CourtListener"
            className="shrink-0 text-muted-foreground transition-colors hover:text-foreground"
          >
            <ExternalLink className="h-4 w-4" />
          </a>
        )}
      </div>

      <p className="font-mono-citation text-xs text-muted-foreground">
        {citation.citation_string}
      </p>

      <div className="flex flex-wrap items-center gap-1.5">
        <CourtBadge court={citation.court} />

        {citation.is_valid ? (
          <span className="inline-flex items-center gap-1 rounded-full border border-success/30 bg-success/10 px-2 py-0.5 text-[11px] font-medium text-success">
            <CheckCircle2 className="h-3 w-3" />
            Valid
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 rounded-full border border-error/30 bg-error/10 px-2 py-0.5 text-[11px] font-medium text-error">
            &#9888; Superseded
            {citation.superseded_by ? ` by ${citation.superseded_by}` : ""}
          </span>
        )}
      </div>

      <Button
        variant="ghost"
        size="sm"
        disabled={isSaved}
        className="mt-1 justify-start self-start px-2 text-muted-foreground disabled:opacity-100 disabled:text-success"
        onClick={() => {
          addCitation(citation, visaCategory);
          toast.success("Added to research folder", {
            description: citation.case_name,
          });
        }}
      >
        {isSaved ? (
          <>
            <BookmarkCheck className="h-3.5 w-3.5" />
            Added to Folder
          </>
        ) : (
          <>
            <Bookmark className="h-3.5 w-3.5" />
            Add to Research Folder
          </>
        )}
      </Button>
    </motion.div>
  );
}
