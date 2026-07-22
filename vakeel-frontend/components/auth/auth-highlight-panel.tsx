"use client";

import * as React from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { GitFork, Network, ShieldCheck } from "lucide-react";

const HIGHLIGHTS = [
  {
    icon: Network,
    title: "Multi-hop precedent tracing",
    description:
      "Follows a BIA holding through circuit courts to current USCIS policy — not just a keyword match.",
  },
  {
    icon: GitFork,
    title: "Circuit split detection",
    description:
      "Conflicting circuit authority is surfaced automatically, with a note on what controls in your jurisdiction.",
  },
  {
    icon: ShieldCheck,
    title: "Verified citations, every time",
    description:
      "Every case name and statute is checked against the source before it reaches you.",
  },
];

const STATS = [
  { value: "7M+", label: "Opinions indexed" },
  { value: "2.9s", label: "Avg. response" },
  { value: "85%", label: "Benchmark accuracy" },
];

const ROTATE_INTERVAL_MS = 4500;

export function AuthHighlightPanel() {
  const [index, setIndex] = React.useState(0);
  const prefersReducedMotion = useReducedMotion();

  React.useEffect(() => {
    const timer = setInterval(() => {
      setIndex((i) => (i + 1) % HIGHLIGHTS.length);
    }, ROTATE_INTERVAL_MS);
    return () => clearInterval(timer);
  }, []);

  const active = HIGHLIGHTS[index];

  return (
    <div className="relative flex h-full flex-col justify-end p-12 xl:p-16">
      <div className="mb-10 h-32">
        <AnimatePresence mode="wait">
          <motion.div
            key={active.title}
            initial={prefersReducedMotion ? undefined : { opacity: 0, y: 12 }}
            animate={prefersReducedMotion ? undefined : { opacity: 1, y: 0 }}
            exit={prefersReducedMotion ? undefined : { opacity: 0, y: -12 }}
            transition={{ duration: 0.4, ease: "easeOut" }}
          >
            <span className="flex h-11 w-11 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <active.icon className="h-5 w-5" />
            </span>
            <h2 className="mt-5 max-w-sm text-2xl font-semibold leading-snug text-foreground">
              {active.title}
            </h2>
            <p className="mt-3 max-w-sm text-sm leading-relaxed text-muted-foreground">
              {active.description}
            </p>
          </motion.div>
        </AnimatePresence>
      </div>

      <div className="mb-8 flex gap-1.5">
        {HIGHLIGHTS.map((highlight, i) => (
          <span
            key={highlight.title}
            className={`h-1 flex-1 rounded-full transition-colors duration-300 ${
              i === index ? "bg-primary" : "bg-border"
            }`}
          />
        ))}
      </div>

      <div className="grid grid-cols-3 gap-6 border-t border-border pt-8">
        {STATS.map((stat) => (
          <div key={stat.label}>
            <p className="font-mono-citation text-xl font-semibold text-foreground">
              {stat.value}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">{stat.label}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
