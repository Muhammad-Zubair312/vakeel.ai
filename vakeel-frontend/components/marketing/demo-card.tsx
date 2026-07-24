"use client";

import * as React from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { CheckCircle2, Search, Sparkles } from "lucide-react";
import { cn } from "@/lib/utils";

const CITATIONS = [
  { label: "Matter of Silva-Trevino, 26 I&N Dec. 826 (BIA 2016)", valid: true },
  { label: "8 U.S.C. § 1229b(a)(3)", valid: true },
  { label: "Pereida v. Wilkinson, 141 S. Ct. 754 (2021)", valid: true },
];

export function DemoCard({
  className,
  tilt = false,
}: {
  className?: string;
  tilt?: boolean;
}) {
  const prefersReducedMotion = useReducedMotion();
  const { scrollY } = useScroll();
  const parallaxY = useTransform(scrollY, [0, 900], [0, 50]);
  const rotate = tilt ? -3 : 0;
  const [mounted, setMounted] = React.useState(false);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  return (
    <motion.div style={!prefersReducedMotion && tilt ? { y: parallaxY } : undefined}>
      <motion.div
        className={cn(
          "w-[340px] rounded-xl border border-border bg-surface/90 p-4 shadow-panel backdrop-blur-xl sm:w-[380px]",
          tilt && "shadow-hero-card",
          className
        )}
        initial={!mounted || prefersReducedMotion ? { opacity: 1, y: 0, rotate } : { opacity: 0, y: 24, rotate }}
        animate={
          prefersReducedMotion
            ? undefined
            : { opacity: 1, y: 0, rotate, transition: { duration: 0.7, delay: 0.3 } }
        }
      >
        <div className="mb-3 flex items-center gap-2 border-b border-border pb-3">
          <Search className="h-3.5 w-3.5 text-muted-foreground" />
          <p className="text-xs text-muted-foreground">
            Is a divisible-statute conviction an aggravated felony for
            cancellation eligibility?
          </p>
        </div>

        <div className="mb-3 flex items-center gap-1.5">
          <Sparkles className="h-3.5 w-3.5 text-secondary" />
          <span className="text-[11px] font-medium uppercase tracking-wide text-secondary">
            Reasoning chain · 4 hops
          </span>
        </div>

        <p className="mb-3 text-sm leading-relaxed text-foreground">
          Under the categorical approach, courts examine the{" "}
          <span className="font-mono-citation text-primary">least culpable</span>{" "}
          conduct criminalized by the statute. Where the statute is divisible,
          the modified categorical approach applies&hellip;
        </p>

        <div className="space-y-1.5">
          {CITATIONS.map((citation) => (
            <div
              key={citation.label}
              className="flex items-center gap-2 rounded-md bg-background/60 px-2 py-1.5"
            >
              <CheckCircle2 className="h-3 w-3 shrink-0 text-success" />
              <span className="truncate font-mono-citation text-[11px] text-muted-foreground">
                {citation.label}
              </span>
            </div>
          ))}
        </div>

        <div className="mt-3 flex items-center justify-between border-t border-border pt-3">
          <span className="text-[11px] text-muted-foreground">Confidence</span>
          <span className="text-[11px] font-semibold text-success">94%</span>
        </div>
      </motion.div>
    </motion.div>
  );
}
