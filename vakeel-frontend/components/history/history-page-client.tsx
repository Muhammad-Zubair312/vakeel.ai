"use client";

import * as React from "react";
import { ChevronLeft, ChevronRight, Download, History as HistoryIcon, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { HistoryFilters, type HistoryFiltersState } from "@/components/history/history-filters";
import { HistoryTable, type HistoryRow } from "@/components/history/history-table";
import { EmptyState } from "@/components/shared/empty-state";
import { useResearchStore } from "@/lib/store";
import { exportQueriesToPdf } from "@/lib/export";

const PAGE_SIZE = 25;

const DEFAULT_FILTERS: HistoryFiltersState = {
  search: "",
  dateFrom: "",
  dateTo: "",
  visaCategory: "All",
  confidence: "all",
};

function matchesConfidence(confidence: number, filter: HistoryFiltersState["confidence"]) {
  if (filter === "all") return true;
  if (filter === "high") return confidence >= 0.8;
  if (filter === "medium") return confidence >= 0.6 && confidence < 0.8;
  return confidence < 0.6;
}

export function HistoryPageClient() {
  const history = useResearchStore((s) => s.history);
  const resultsByQueryId = useResearchStore((s) => s.resultsByQueryId);
  const removeFromHistory = useResearchStore((s) => s.removeFromHistory);

  const [filters, setFilters] = React.useState<HistoryFiltersState>(DEFAULT_FILTERS);
  const [page, setPage] = React.useState(1);
  const [selectedIds, setSelectedIds] = React.useState<Set<string>>(new Set());

  const filteredRows: HistoryRow[] = React.useMemo(() => {
    return history
      .map((query) => ({ query, result: resultsByQueryId[query.id] }))
      .filter(({ query, result }) => {
        if (
          filters.search &&
          !query.query.toLowerCase().includes(filters.search.toLowerCase())
        ) {
          return false;
        }
        if (filters.dateFrom && new Date(query.created_at) < new Date(filters.dateFrom)) {
          return false;
        }
        if (filters.dateTo && new Date(query.created_at) > new Date(`${filters.dateTo}T23:59:59`)) {
          return false;
        }
        if (filters.visaCategory !== "All" && query.query_type !== filters.visaCategory) {
          return false;
        }
        if (result && !matchesConfidence(result.confidence, filters.confidence)) {
          return false;
        }
        if (!result && filters.confidence !== "all") {
          return false;
        }
        return true;
      });
  }, [history, resultsByQueryId, filters]);

  const totalPages = Math.max(1, Math.ceil(filteredRows.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRows = filteredRows.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  function updateFilters(next: HistoryFiltersState) {
    setFilters(next);
    setPage(1);
  }

  function toggleSelect(id: string) {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  function toggleSelectAll() {
    setSelectedIds((prev) => {
      const pageIds = pageRows.map((r) => r.query.id);
      const allSelected = pageIds.every((id) => prev.has(id));
      const next = new Set(prev);
      if (allSelected) {
        pageIds.forEach((id) => next.delete(id));
      } else {
        pageIds.forEach((id) => next.add(id));
      }
      return next;
    });
  }

  function handleDeleteSelected() {
    removeFromHistory(Array.from(selectedIds));
    setSelectedIds(new Set());
  }

  function handleExportPdf() {
    const targetRows =
      selectedIds.size > 0 ? pageRows.filter((r) => selectedIds.has(r.query.id)) : pageRows;
    exportQueriesToPdf(
      targetRows.map((r) => r.query),
      resultsByQueryId
    );
  }

  const allPageSelected = pageRows.length > 0 && pageRows.every((r) => selectedIds.has(r.query.id));

  if (history.length === 0) {
    return (
      <EmptyState
        icon={HistoryIcon}
        heading="No research history yet. Start your first query."
        cta={{ label: "Go to Research", href: "/research" }}
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h1 className="text-lg font-semibold text-foreground">History</h1>
        <div className="flex items-center gap-2">
          {selectedIds.size > 0 && (
            <Button variant="outline" size="sm" onClick={handleDeleteSelected}>
              <Trash2 className="h-3.5 w-3.5" />
              Delete selected ({selectedIds.size})
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={handleExportPdf}>
            <Download className="h-3.5 w-3.5" />
            Export to PDF
          </Button>
        </div>
      </div>

      <HistoryFilters filters={filters} onChange={updateFilters} />

      {filteredRows.length === 0 ? (
        <p className="rounded-lg border border-border bg-surface p-8 text-center text-sm text-muted-foreground">
          No queries match your filters.
        </p>
      ) : (
        <div className="rounded-lg border border-border bg-surface">
          <HistoryTable
            rows={pageRows}
            selectedIds={selectedIds}
            onToggleSelect={toggleSelect}
            onToggleSelectAll={toggleSelectAll}
            allSelected={allPageSelected}
          />
        </div>
      )}

      {totalPages > 1 && (
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>
            Page {currentPage} of {totalPages} &middot; {filteredRows.length} queries
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={currentPage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Prev
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={currentPage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            >
              Next
              <ChevronRight className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
