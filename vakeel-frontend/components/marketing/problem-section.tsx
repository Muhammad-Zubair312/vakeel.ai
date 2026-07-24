import { ArrowRight } from "lucide-react";
import { ScrollReveal } from "@/components/shared/scroll-reveal";

interface Comparison {
  before: string;
  after: string;
  context: string;
}

const COMPARISONS: Comparison[] = [
  {
    context: "Time to answer",
    before: "Manual BIA research: 4–6 hours",
    after: "Vakeel.ai: 2.9 seconds",
  },
  {
    context: "Method",
    before: "Westlaw: keyword search",
    after: "Vakeel.ai: multi-hop reasoning",
  },
  {
    context: "Specialization",
    before: "Harvey AI: not immigration-specialized",
    after: "Vakeel.ai: BIA + Circuit + USCIS",
  },
];

export function ProblemSection() {
  return (
    <section className="border-b border-border bg-background py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <ScrollReveal className="mx-auto max-w-2xl text-center">
          <h2 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            General-purpose research tools weren&rsquo;t built for
            immigration law
          </h2>
          <p className="mt-4 text-base text-muted-foreground">
            Keyword search finds documents. It doesn&rsquo;t trace how a BIA
            holding survives — or dies — as it moves through circuit courts.
          </p>
        </ScrollReveal>

        <div className="mt-16 grid grid-cols-1 gap-6 md:grid-cols-3">
          {COMPARISONS.map((item, i) => (
            <ScrollReveal key={item.context} delay={i * 0.1}>
              <div className="flex h-full flex-col rounded-xl border border-border bg-surface p-6 transition-all duration-300 hover:-translate-y-1 hover:border-primary/30 hover:shadow-panel">
                <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
                  {item.context}
                </span>

                <div className="mt-4 flex items-start gap-2 rounded-lg border border-error/20 bg-error/5 px-3 py-2.5">
                  <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-error" />
                  <p className="text-sm text-muted-foreground">
                    {item.before}
                  </p>
                </div>

                <div className="my-2 flex justify-center">
                  <ArrowRight className="h-4 w-4 rotate-90 text-muted-foreground/50" />
                </div>

                <div className="flex items-start gap-2 rounded-lg border border-success/20 bg-success/5 px-3 py-2.5">
                  <span className="mt-0.5 h-1.5 w-1.5 shrink-0 rounded-full bg-success" />
                  <p className="text-sm font-medium text-foreground">
                    {item.after}
                  </p>
                </div>
              </div>
            </ScrollReveal>
          ))}
        </div>
      </div>
    </section>
  );
}
