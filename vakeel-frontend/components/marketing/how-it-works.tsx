import { CheckCircle2, MessageSquareText, Network } from "lucide-react";
import { ScrollReveal } from "@/components/shared/scroll-reveal";
import { MiniGraph } from "@/components/marketing/mini-graph";

const STEPS = [
  {
    number: "01",
    icon: MessageSquareText,
    title: "Ask in plain English",
    description:
      "No boolean strings, no field codes. Describe the fact pattern the way you would to a colleague.",
  },
  {
    number: "02",
    icon: Network,
    title: "Context Graph traces precedent chains",
    description:
      "The agent walks BIA holdings through circuit splits and current agency guidance — hop by hop, not keyword by keyword.",
  },
  {
    number: "03",
    icon: CheckCircle2,
    title: "Verified, cited answer with circuit awareness",
    description:
      "Every citation is checked against the source. Circuit conflicts and superseded holdings are flagged, not buried.",
  },
];

export function HowItWorks() {
  return (
    <section id="how-it-works" className="border-b border-border bg-background py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <ScrollReveal className="mx-auto max-w-2xl text-center">
          <span className="text-xs font-medium uppercase tracking-wide text-secondary">
            How it works
          </span>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Multi-hop reasoning, not a search index
          </h2>
        </ScrollReveal>

        <div className="mt-16 grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Step 1 */}
          <ScrollReveal delay={0}>
            <div className="flex h-full flex-col rounded-xl border border-border bg-surface p-6 transition-all duration-300 hover:-translate-y-1 hover:border-primary/30 hover:shadow-panel">
              <StepHeader step={STEPS[0]} />
              <div className="mt-6 flex-1 rounded-lg border border-border bg-background p-4">
                <div className="flex items-center gap-2 rounded-md border border-input bg-transparent px-3 py-2.5">
                  <MessageSquareText className="h-3.5 w-3.5 text-muted-foreground" />
                  <span className="text-xs text-muted-foreground">
                    Can a client with an old CIMT waive inadmissibility
                    under 212(h)?
                  </span>
                </div>
              </div>
            </div>
          </ScrollReveal>

          {/* Step 2 */}
          <ScrollReveal delay={0.1}>
            <div className="flex h-full flex-col rounded-xl border border-border bg-surface p-6 transition-all duration-300 hover:-translate-y-1 hover:border-primary/30 hover:shadow-panel">
              <StepHeader step={STEPS[1]} />
              <div className="mt-6 flex-1 rounded-lg border border-border bg-background p-2">
                <MiniGraph />
              </div>
            </div>
          </ScrollReveal>

          {/* Step 3 */}
          <ScrollReveal delay={0.2}>
            <div className="flex h-full flex-col rounded-xl border border-border bg-surface p-6 transition-all duration-300 hover:-translate-y-1 hover:border-primary/30 hover:shadow-panel">
              <StepHeader step={STEPS[2]} />
              <div className="mt-6 flex-1 space-y-2 rounded-lg border border-border bg-background p-4">
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                  <span className="font-mono-citation text-[11px] text-muted-foreground">
                    Matter of Bustamante, 25 I&amp;N Dec. 564
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                  <span className="font-mono-citation text-[11px] text-muted-foreground">
                    INA § 212(h)
                  </span>
                </div>
                <div className="flex items-center justify-between border-t border-border pt-2">
                  <span className="text-[11px] text-warning">
                    Circuit split: 9th v. 3rd
                  </span>
                  <span className="text-[11px] font-semibold text-success">
                    91% confidence
                  </span>
                </div>
              </div>
            </div>
          </ScrollReveal>
        </div>
      </div>
    </section>
  );
}

function StepHeader({
  step,
}: {
  step: (typeof STEPS)[number];
}) {
  const Icon = step.icon;
  return (
    <div>
      <div className="flex items-center justify-between">
        <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
          <Icon className="h-5 w-5" />
        </span>
        <span className="font-mono-citation text-xs text-muted-foreground/60">
          {step.number}
        </span>
      </div>
      <h3 className="mt-4 text-lg font-semibold text-foreground">
        {step.title}
      </h3>
      <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
        {step.description}
      </p>
    </div>
  );
}
