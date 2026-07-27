import { GitCompareArrows, Library, Search, Sparkles, CheckCircle2 } from "lucide-react";
import { Disclosure } from "@/components/shared/disclosure";
import type { ReasoningStep } from "@/lib/types";

export interface ReasoningChainProps {
  steps: ReasoningStep[];
}

const ACTION_ICON: Record<string, typeof Search> = {
  search: Search,
  retrieve_evidence: Library,
  cross_reference: GitCompareArrows,
  analyze: Sparkles,
  synthesize: CheckCircle2,
  classify_and_plan: Sparkles,
  validate_and_draft: CheckCircle2,
};

export function ReasoningChain({ steps }: ReasoningChainProps) {
  if (steps.length === 0) return null;

  return (
    <Disclosure label="View Reasoning Chain">
      <ol className="space-y-3">
        {steps.map((step) => {
          const Icon = ACTION_ICON[step.action] || Sparkles;
          return (
            <li key={step.step_number} className="flex items-start gap-3">
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-primary/10 text-xs font-semibold text-primary">
                {step.step_number}
              </span>
              <span className="mt-1.5 shrink-0 text-muted-foreground">
                <Icon className="h-3.5 w-3.5" />
              </span>
              <p className="flex-1 text-sm text-foreground">{step.finding}</p>
              <span className="shrink-0 rounded-full border border-border bg-background px-2 py-0.5 text-[11px] text-muted-foreground">
                {Math.round(step.confidence * 100)}%
              </span>
            </li>
          );
        })}
      </ol>
    </Disclosure>
  );
}
