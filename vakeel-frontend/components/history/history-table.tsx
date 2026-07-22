"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, ExternalLink, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { CitationList } from "@/components/research/citation-list";
import { ConfidenceBadge } from "@/components/shared/confidence-badge";
import { Disclosure } from "@/components/shared/disclosure";
import { VisaCategoryPill } from "@/components/shared/visa-category-pill";
import { cn } from "@/lib/utils";
import { useResearchStore } from "@/lib/store";
import type { ResearchQuery, ResearchResult } from "@/lib/types";

export interface HistoryRow {
  query: ResearchQuery;
  result?: ResearchResult;
}

export interface HistoryTableProps {
  rows: HistoryRow[];
  selectedIds: Set<string>;
  onToggleSelect: (id: string) => void;
  onToggleSelectAll: () => void;
  allSelected: boolean;
}

export function HistoryTable({
  rows,
  selectedIds,
  onToggleSelect,
  onToggleSelectAll,
  allSelected,
}: HistoryTableProps) {
  const router = useRouter();
  const [expandedId, setExpandedId] = React.useState<string | null>(null);
  const loadFromHistory = useResearchStore((s) => s.loadFromHistory);
  const removeFromHistory = useResearchStore((s) => s.removeFromHistory);

  function openInResearch(id: string) {
    loadFromHistory(id);
    router.push("/research");
  }

  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead className="w-10">
            <Checkbox
              checked={allSelected && rows.length > 0}
              onCheckedChange={onToggleSelectAll}
              aria-label="Select all"
            />
          </TableHead>
          <TableHead>Query</TableHead>
          <TableHead className="w-36">Date</TableHead>
          <TableHead className="w-28">Confidence</TableHead>
          <TableHead className="w-28">Circuit Split</TableHead>
          <TableHead className="w-32 text-right">Actions</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(({ query, result }) => {
          const isExpanded = expandedId === query.id;
          return (
            <React.Fragment key={query.id}>
              <TableRow
                className="cursor-pointer"
                onClick={() => setExpandedId(isExpanded ? null : query.id)}
              >
                <TableCell onClick={(e) => e.stopPropagation()}>
                  <Checkbox
                    checked={selectedIds.has(query.id)}
                    onCheckedChange={() => onToggleSelect(query.id)}
                    aria-label={`Select ${query.query}`}
                  />
                </TableCell>
                <TableCell className="max-w-md">
                  <div className="flex items-center gap-2">
                    <span className="line-clamp-1 text-foreground">{query.query}</span>
                    <VisaCategoryPill category={query.query_type} className="shrink-0" />
                  </div>
                </TableCell>
                <TableCell className="text-xs text-muted-foreground">
                  {new Date(query.created_at).toLocaleDateString()}
                </TableCell>
                <TableCell>
                  {result ? (
                    <ConfidenceBadge confidence={result.confidence} variant="solid" />
                  ) : (
                    <span className="text-xs text-muted-foreground">—</span>
                  )}
                </TableCell>
                <TableCell>
                  {result?.circuit_split?.exists ? (
                    <span className="inline-flex rounded-full border border-warning/30 bg-warning/10 px-2 py-0.5 text-[11px] font-medium text-warning">
                      Split
                    </span>
                  ) : (
                    <span className="text-xs text-muted-foreground">None</span>
                  )}
                </TableCell>
                <TableCell onClick={(e) => e.stopPropagation()}>
                  <div className="flex justify-end gap-1">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7"
                      onClick={() => openInResearch(query.id)}
                      aria-label="Open in research"
                    >
                      <ExternalLink className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-error hover:text-error"
                      onClick={() => removeFromHistory([query.id])}
                      aria-label="Delete"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7"
                      onClick={() => setExpandedId(isExpanded ? null : query.id)}
                      aria-label={isExpanded ? "Collapse" : "Expand"}
                    >
                      <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", isExpanded && "rotate-180")} />
                    </Button>
                  </div>
                </TableCell>
              </TableRow>

              {isExpanded && (
                <TableRow className="hover:bg-transparent">
                  <TableCell colSpan={6} className="bg-background">
                    <div className="space-y-4 p-4">
                      {result ? (
                        <>
                          <p className="text-justify text-sm leading-relaxed text-foreground">
                            {result.answer}
                          </p>
                          <CitationList citations={result.citations} visaCategory={query.query_type} />
                          <Disclosure label="Disclaimer" defaultOpen>
                            <p className="text-xs leading-relaxed text-muted-foreground">
                              {result.disclaimer}
                            </p>
                          </Disclosure>
                        </>
                      ) : (
                        <p className="text-sm text-muted-foreground">No result stored for this query.</p>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              )}
            </React.Fragment>
          );
        })}
      </TableBody>
    </Table>
  );
}
