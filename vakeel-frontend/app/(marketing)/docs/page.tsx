import type { Metadata } from "next";
import {
  BookOpen,
  Code2,
  GitFork,
  Network,
  Terminal,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { ScrollReveal } from "@/components/shared/scroll-reveal";

export const metadata: Metadata = {
  title: "Documentation — Vakeel.ai",
  description: "Getting started with Vakeel.ai.",
};

const DOCS = [
  {
    icon: Terminal,
    title: "Quick Start",
    description:
      "Set up your firm workspace and run your first query in under five minutes.",
  },
  {
    icon: Code2,
    title: "API Reference",
    description:
      "Endpoints, authentication, and response schemas for integrating Vakeel.ai programmatically.",
  },
  {
    icon: BookOpen,
    title: "Query Syntax",
    description:
      "Structure your research questions to get precise, multi-hop precedent tracing.",
  },
  {
    icon: GitFork,
    title: "Circuit Split Detection",
    description:
      "How Vakeel.ai surfaces conflicting circuit authority and flags controlling jurisdiction.",
  },
  {
    icon: Network,
    title: "Context Graph",
    description:
      "Understand how BIA decisions, circuit courts, and USCIS policy are linked under the hood.",
  },
];

export default function DocsPage() {
  return (
    <section className="relative isolate overflow-hidden border-b border-border bg-background py-24 sm:py-28">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-40 top-0 h-[28rem] w-[28rem] rounded-full bg-primary/10 blur-[110px]"
      />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <ScrollReveal className="mx-auto max-w-2xl text-center">
          <span className="text-xs font-medium uppercase tracking-wide text-primary">
            Docs
          </span>
          <h1 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Documentation
          </h1>
          <p className="mt-4 text-lg leading-relaxed text-foreground/80">
            Getting started with Vakeel.ai
          </p>
        </ScrollReveal>

        <div className="mt-16 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {DOCS.map((doc, i) => (
            <ScrollReveal key={doc.title} delay={(i % 3) * 0.08}>
              <div className="group relative flex h-full flex-col overflow-hidden rounded-xl border border-border bg-surface/50 p-6 backdrop-blur-sm transition-all duration-300 hover:-translate-y-1 hover:border-primary/40 hover:bg-surface/80 hover:shadow-panel">
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute -right-8 -top-8 h-24 w-24 rounded-full bg-primary/10 opacity-0 blur-2xl transition-opacity duration-300 group-hover:opacity-100"
                />
                <div className="relative flex items-start justify-between gap-3">
                  <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
                    <doc.icon className="h-5 w-5" />
                  </span>
                  <Badge
                    variant="secondary"
                    className="shrink-0 bg-surface text-muted-foreground"
                  >
                    Coming soon
                  </Badge>
                </div>
                <h3 className="relative mt-4 text-base font-semibold text-foreground">
                  {doc.title}
                </h3>
                <p className="relative mt-2 text-sm leading-relaxed text-muted-foreground">
                  {doc.description}
                </p>
              </div>
            </ScrollReveal>
          ))}
        </div>
      </div>
    </section>
  );
}
