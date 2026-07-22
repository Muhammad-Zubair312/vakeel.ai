"use client";

import { Search } from "lucide-react";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { QUERY_TYPES } from "@/lib/types";

export type ConfidenceFilter = "all" | "high" | "medium" | "low";

export interface HistoryFiltersState {
  search: string;
  dateFrom: string;
  dateTo: string;
  visaCategory: string;
  confidence: ConfidenceFilter;
}

export interface HistoryFiltersProps {
  filters: HistoryFiltersState;
  onChange: (filters: HistoryFiltersState) => void;
}

export function HistoryFilters({ filters, onChange }: HistoryFiltersProps) {
  function update<K extends keyof HistoryFiltersState>(key: K, value: HistoryFiltersState[K]) {
    onChange({ ...filters, [key]: value });
  }

  return (
    <div className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4 sm:flex-row sm:flex-wrap sm:items-center">
      <div className="relative flex-1 sm:min-w-[220px]">
        <Search className="absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
        <Input
          value={filters.search}
          onChange={(e) => update("search", e.target.value)}
          placeholder="Search query text…"
          className="pl-8"
        />
      </div>

      <div className="flex items-center gap-2">
        <Input
          type="date"
          value={filters.dateFrom}
          onChange={(e) => update("dateFrom", e.target.value)}
          className="w-[150px]"
          aria-label="From date"
        />
        <span className="text-xs text-muted-foreground">to</span>
        <Input
          type="date"
          value={filters.dateTo}
          onChange={(e) => update("dateTo", e.target.value)}
          className="w-[150px]"
          aria-label="To date"
        />
      </div>

      <Select value={filters.visaCategory} onValueChange={(v) => update("visaCategory", v)}>
        <SelectTrigger className="w-[160px]">
          <SelectValue placeholder="Visa category" />
        </SelectTrigger>
        <SelectContent>
          {QUERY_TYPES.map((type) => (
            <SelectItem key={type} value={type}>
              {type}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={filters.confidence}
        onValueChange={(v) => update("confidence", v as ConfidenceFilter)}
      >
        <SelectTrigger className="w-[170px]">
          <SelectValue placeholder="Confidence" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="all">Any confidence</SelectItem>
          <SelectItem value="high">High (80%+)</SelectItem>
          <SelectItem value="medium">Medium (60–79%)</SelectItem>
          <SelectItem value="low">Low (&lt;60%)</SelectItem>
        </SelectContent>
      </Select>
    </div>
  );
}
