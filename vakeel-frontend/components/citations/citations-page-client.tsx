"use client";

import * as React from "react";
import { Bookmark, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { CitationCard } from "@/components/citations/citation-card";
import {
  CitationsFilters,
  type CitationsFiltersState,
} from "@/components/citations/citations-filters";
import { EmptyState } from "@/components/shared/empty-state";
import { useCitationsStore } from "@/lib/store";
import { exportCitationsToCsv } from "@/lib/export";

const DEFAULT_FILTERS: CitationsFiltersState = {
  court: "All",
  visaCategory: "All",
};

export function CitationsPageClient() {
  const saved = useCitationsStore((s) => s.saved);
  const [filters, setFilters] = React.useState<CitationsFiltersState>(DEFAULT_FILTERS);
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  const courts = React.useMemo(
    () => Array.from(new Set(saved.map((c) => c.court))).sort(),
    [saved]
  );

  const filtered = React.useMemo(() => {
    return saved.filter((c) => {
      if (filters.court !== "All" && c.court !== filters.court) return false;
      if (filters.visaCategory !== "All" && c.visa_category !== filters.visaCategory) return false;
      return true;
    });
  }, [saved, filters]);

  if (!mounted) {
    return null;
  }

  if (saved.length === 0) {
    return (
      <EmptyState
        icon={Bookmark}
        heading="No saved citations yet"
        description='Use "Add to Research Folder" on any citation from a research result to save it here.'
      />
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-lg font-semibold text-foreground">Citations ({filtered.length})</h1>
        <div className="flex items-center gap-3">
          <CitationsFilters filters={filters} onChange={setFilters} courts={courts} />
          <Button variant="outline" size="sm" onClick={() => exportCitationsToCsv(filtered)}>
            <Download className="h-3.5 w-3.5" />
            Export to CSV
          </Button>
        </div>
      </div>

      {filtered.length === 0 ? (
        <p className="rounded-lg border border-border bg-surface p-8 text-center text-sm text-muted-foreground">
          No saved citations match your filters.
        </p>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((citation, i) => (
            <CitationCard key={citation.id} citation={citation} index={i} />
          ))}
        </div>
      )}
    </div>
  );
}
