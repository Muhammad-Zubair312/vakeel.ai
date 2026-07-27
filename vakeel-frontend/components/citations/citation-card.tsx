"use client";

import * as React from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Copy, ExternalLink, Plus, Trash2, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { CourtBadge } from "@/components/shared/court-badge";
import { VisaCategoryPill } from "@/components/shared/visa-category-pill";
import { useCitationsStore } from "@/lib/store";
import { formatBluebookCitation } from "@/lib/export";
import type { SavedCitation } from "@/lib/types";
import { toast } from "sonner";

export interface CitationCardProps {
  citation: SavedCitation;
  index: number;
}

export function CitationCard({ citation, index }: CitationCardProps) {
  const removeCitation = useCitationsStore((s) => s.removeCitation);
  const updateNotes = useCitationsStore((s) => s.updateNotes);
  const addTag = useCitationsStore((s) => s.addTag);
  const removeTag = useCitationsStore((s) => s.removeTag);

  const [notes, setNotes] = React.useState(citation.notes);
  const [tagDraft, setTagDraft] = React.useState("");
  const prefersReducedMotion = useReducedMotion();

  function commitNotes() {
    if (notes !== citation.notes) updateNotes(citation.id, notes);
  }

  function handleTagKeyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" && tagDraft.trim()) {
      event.preventDefault();
      addTag(citation.id, tagDraft.trim());
      setTagDraft("");
    }
  }

  function copyBluebook() {
    const formatted = formatBluebookCitation(citation.case_name, citation.citation_string);
    navigator.clipboard
      .writeText(formatted)
      .then(() => {
        toast.success("Citation copied", { description: formatted });
      })
      .catch(() => {
        toast.error("Couldn't copy citation", {
          description: "Your browser blocked clipboard access.",
        });
      });
  }

  return (
    <motion.div
      initial={prefersReducedMotion ? undefined : { opacity: 0, y: 12 }}
      animate={prefersReducedMotion ? undefined : { opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay: Math.min(index, 8) * 0.05, ease: "easeOut" }}
      className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4"
    >
      <div className="flex items-start justify-between gap-2">
        <p className="text-sm font-bold text-foreground">{citation.case_name}</p>
        <div className="flex shrink-0 items-center gap-1">
          {citation.url ? (
            <a
              href={citation.url}
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Open ${citation.case_name} on CourtListener`}
              className="text-muted-foreground transition-colors hover:text-foreground"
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
              className="text-muted-foreground transition-colors hover:text-foreground"
            >
              <ExternalLink className="h-4 w-4" />
            </a>
          )}
          <button
            type="button"
            onClick={() => removeCitation(citation.id)}
            aria-label="Remove from folder"
            className="text-muted-foreground transition-colors hover:text-error"
          >
            <Trash2 className="h-4 w-4" />
          </button>
        </div>
      </div>

      <p className="font-mono-citation text-xs text-muted-foreground">{citation.citation_string}</p>

      <div className="flex flex-wrap items-center gap-1.5">
        <CourtBadge court={citation.court} />
        {citation.visa_category && <VisaCategoryPill category={citation.visa_category} />}
        <span className="text-[11px] text-muted-foreground">
          Saved {new Date(citation.saved_at).toLocaleDateString()}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-1.5">
        {citation.tags.map((tag) => (
          <Badge key={tag} variant="secondary" className="gap-1 pr-1 text-[11px]">
            {tag}
            <button
              type="button"
              onClick={() => removeTag(citation.id, tag)}
              aria-label={`Remove tag ${tag}`}
              className="rounded-full hover:bg-background/40"
            >
              <X className="h-2.5 w-2.5" />
            </button>
          </Badge>
        ))}
        <div className="flex items-center gap-1">
          <Input
            value={tagDraft}
            onChange={(e) => setTagDraft(e.target.value)}
            onKeyDown={handleTagKeyDown}
            placeholder="Add tag…"
            className="h-6 w-24 px-1.5 text-[11px]"
          />
          <button
            type="button"
            onClick={() => {
              if (tagDraft.trim()) {
                addTag(citation.id, tagDraft.trim());
                setTagDraft("");
              }
            }}
            aria-label="Add tag"
            className="text-muted-foreground hover:text-foreground"
          >
            <Plus className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <Textarea
        value={notes}
        onChange={(e) => setNotes(e.target.value)}
        onBlur={commitNotes}
        placeholder="Add notes…"
        className="min-h-[60px] text-xs"
      />

      <Button variant="ghost" size="sm" className="justify-start self-start px-2 text-muted-foreground" onClick={copyBluebook}>
        <Copy className="h-3.5 w-3.5" />
        Copy citation
      </Button>
    </motion.div>
  );
}
