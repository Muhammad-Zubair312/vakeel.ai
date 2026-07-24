import {
  BadgeCheck,
  Database,
  GitFork,
  Lock,
  Network,
  RefreshCw,
} from "lucide-react";
import { ScrollReveal } from "@/components/shared/scroll-reveal";

const FEATURES = [
  {
    icon: Network,
    title: "Multi-hop BIA → Circuit → USCIS Tracing",
    description:
      "Follows a holding across every layer it passes through, not just the first hit that matches your keywords.",
  },
  {
    icon: GitFork,
    title: "Circuit Split Detection",
    description:
      "Surfaces conflicting circuit authority automatically and flags which controls in your client's jurisdiction.",
  },
  {
    icon: RefreshCw,
    title: "Real-time Policy Freshness",
    description:
      "Every answer is checked against current USCIS policy manuals — stale guidance is flagged, not cited.",
  },
  {
    icon: Database,
    title: "7M+ US Court Opinions",
    description:
      "Federal and BIA decisions indexed and cross-linked, updated continuously as new opinions publish.",
  },
  {
    icon: Lock,
    title: "Multi-tenant Firm Isolation",
    description:
      "Firm data, query history, and custom research never cross tenant boundaries — architected, not bolted on.",
  },
  {
    icon: BadgeCheck,
    title: "Automated Citation Verification",
    description:
      "Every citation is validated against the source before it reaches you — no hallucinated case names.",
  },
];

export function FeatureGrid() {
  return (
    <section id="features" className="border-b border-border bg-background py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <ScrollReveal className="mx-auto max-w-2xl text-center">
          <span className="text-xs font-medium uppercase tracking-wide text-primary">
            Capabilities
          </span>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Built for how immigration law actually works
          </h2>
        </ScrollReveal>

        <div className="mt-16 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {FEATURES.map((feature, i) => (
            <ScrollReveal key={feature.title} delay={(i % 3) * 0.08}>
              <div className="group relative h-full overflow-hidden rounded-xl border border-border bg-surface/50 p-6 backdrop-blur-sm transition-all duration-300 hover:-translate-y-1 hover:border-primary/40 hover:bg-surface/80 hover:shadow-panel">
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute -right-8 -top-8 h-24 w-24 rounded-full bg-primary/10 opacity-0 blur-2xl transition-opacity duration-300 group-hover:opacity-100"
                />
                <span className="relative flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <feature.icon className="h-5 w-5" />
                </span>
                <h3 className="relative mt-4 text-base font-semibold text-foreground">
                  {feature.title}
                </h3>
                <p className="relative mt-2 text-sm leading-relaxed text-muted-foreground">
                  {feature.description}
                </p>
              </div>
            </ScrollReveal>
          ))}
        </div>
      </div>
    </section>
  );
}
