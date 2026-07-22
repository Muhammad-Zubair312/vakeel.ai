"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { QUERY_TYPES } from "@/lib/types";

export interface CitationsFiltersState {
  court: string;
  visaCategory: string;
}

export interface CitationsFiltersProps {
  filters: CitationsFiltersState;
  onChange: (filters: CitationsFiltersState) => void;
  courts: string[];
}

export function CitationsFilters({ filters, onChange, courts }: CitationsFiltersProps) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Select value={filters.court} onValueChange={(v) => onChange({ ...filters, court: v })}>
        <SelectTrigger className="w-[160px]">
          <SelectValue placeholder="Court" />
        </SelectTrigger>
        <SelectContent>
          <SelectItem value="All">All courts</SelectItem>
          {courts.map((court) => (
            <SelectItem key={court} value={court}>
              {court}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>

      <Select
        value={filters.visaCategory}
        onValueChange={(v) => onChange({ ...filters, visaCategory: v })}
      >
        <SelectTrigger className="w-[170px]">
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
    </div>
  );
}
