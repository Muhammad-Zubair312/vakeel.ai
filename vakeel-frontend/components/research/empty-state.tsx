import { Scale } from "lucide-react";
import { EXAMPLE_QUERIES } from "@/lib/mock-research";

export interface EmptyStateProps {
  onSelectExample: (query: string) => void;
}

export function EmptyState({ onSelectExample }: EmptyStateProps) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-4 text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
        <Scale className="h-7 w-7" />
      </span>
      <div>
        <h2 className="text-base font-semibold text-foreground">
          Ask your first research question
        </h2>
        <p className="mt-1 text-sm text-muted-foreground">
          Vakeel.ai traces precedent across BIA, circuit courts, and USCIS policy.
        </p>
      </div>

      <div className="mt-2 flex w-full max-w-lg flex-col gap-2">
        {EXAMPLE_QUERIES.map((query) => (
          <button
            key={query}
            type="button"
            onClick={() => onSelectExample(query)}
            className="rounded-lg border border-border bg-surface px-4 py-2.5 text-left text-sm text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
          >
            <span className="text-primary">Try:</span> {query}
          </button>
        ))}
      </div>
    </div>
  );
}
