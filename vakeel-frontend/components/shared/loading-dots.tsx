"use client";

import { motion, useReducedMotion } from "framer-motion";
import { cn } from "@/lib/utils";

export interface LoadingDotsProps {
  className?: string;
  dotClassName?: string;
}

export function LoadingDots({ className, dotClassName }: LoadingDotsProps) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <span className={cn("inline-flex items-center gap-1", className)} role="status" aria-label="Loading">
      {[0, 1, 2].map((i) => (
        <motion.span
          key={i}
          className={cn("h-1.5 w-1.5 rounded-full bg-current", dotClassName)}
          animate={prefersReducedMotion ? { opacity: 0.6 } : { opacity: [0.3, 1, 0.3] }}
          transition={
            prefersReducedMotion
              ? undefined
              : { duration: 1, repeat: Infinity, delay: i * 0.15, ease: "easeInOut" }
          }
        />
      ))}
    </span>
  );
}
