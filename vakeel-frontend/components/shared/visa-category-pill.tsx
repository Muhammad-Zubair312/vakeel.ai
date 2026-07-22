import { cn } from "@/lib/utils";
import type { QueryType } from "@/lib/types";

const CATEGORY_CLASS: Record<QueryType, string> = {
  All: "border-border bg-muted text-muted-foreground",
  "H-1B": "border-primary/30 bg-primary/10 text-primary",
  Asylum: "border-secondary/30 bg-secondary/10 text-secondary",
  "Family-Based": "border-success/30 bg-success/10 text-success",
  Removal: "border-error/30 bg-error/10 text-error",
  PERM: "border-warning/30 bg-warning/10 text-warning",
};

export interface VisaCategoryPillProps {
  category: QueryType;
  className?: string;
}

export function VisaCategoryPill({ category, className }: VisaCategoryPillProps) {
  return (
    <span
      className={cn(
        "inline-flex rounded-full border px-2 py-0.5 text-[11px] font-medium",
        CATEGORY_CLASS[category],
        className
      )}
    >
      {category}
    </span>
  );
}
