"use client";

import * as React from "react";
import { Loader2, Search } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { QUERY_TYPES, type QueryType } from "@/lib/types";

const MAX_LENGTH = 500;
const MIN_ROWS = 3;
const MAX_ROWS = 8;

export interface QueryInputProps {
  onSubmit: (query: string, queryType: QueryType) => void;
  isLoading: boolean;
  initialValue?: string;
}

export function QueryInput({ onSubmit, isLoading, initialValue = "" }: QueryInputProps) {
  const [value, setValue] = React.useState(initialValue);
  const [queryType, setQueryType] = React.useState<QueryType>("All");
  const textareaRef = React.useRef<HTMLTextAreaElement>(null);

  React.useEffect(() => {
    setValue(initialValue);
  }, [initialValue]);

  React.useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    const lineHeight = 24;
    const minHeight = MIN_ROWS * lineHeight;
    const maxHeight = MAX_ROWS * lineHeight;
    el.style.height = `${Math.min(Math.max(el.scrollHeight, minHeight), maxHeight)}px`;
  }, [value]);

  function handleSubmit() {
    const trimmed = value.trim();
    if (!trimmed || isLoading) return;
    onSubmit(trimmed, queryType);
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
      event.preventDefault();
      handleSubmit();
    }
  }

  return (
    <div className="rounded-xl border border-border bg-surface p-4">
      <textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => setValue(e.target.value.slice(0, MAX_LENGTH))}
        onKeyDown={handleKeyDown}
        rows={MIN_ROWS}
        maxLength={MAX_LENGTH}
        placeholder="Ask about H-1B portability, asylum eligibility, removal defense…"
        className="w-full resize-none bg-transparent text-[15px] leading-6 text-foreground outline-none placeholder:text-muted-foreground focus:ring-0"
      />

      <div className="mt-1 flex justify-end">
        <span className="text-xs text-muted-foreground">
          {value.length} / {MAX_LENGTH}
        </span>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        {QUERY_TYPES.map((type) => (
          <button
            key={type}
            type="button"
            onClick={() => setQueryType(type)}
            className={cn(
              "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
              queryType === type
                ? "border-primary bg-primary/10 text-primary"
                : "border-border bg-background text-muted-foreground hover:border-muted-foreground/30 hover:text-foreground"
            )}
          >
            {type}
          </button>
        ))}
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
        <p className="text-xs text-muted-foreground">
          <kbd className="rounded border border-border bg-background px-1.5 py-0.5 font-mono-citation text-[10px]">
            &#8984;
          </kbd>
          <kbd className="ml-1 rounded border border-border bg-background px-1.5 py-0.5 font-mono-citation text-[10px]">
            Enter
          </kbd>{" "}
          to research
        </p>

        <Button onClick={handleSubmit} disabled={isLoading || !value.trim()}>
          {isLoading ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              Researching…
            </>
          ) : (
            <>
              <Search className="h-4 w-4" />
              Research
            </>
          )}
        </Button>
      </div>
    </div>
  );
}
