"use client";

import { useIsFetching } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";

export function TopLoadingBar() {
  const isFetching = useIsFetching() > 0;
  const prefersReducedMotion = useReducedMotion();

  return (
    <AnimatePresence>
      {isFetching && (
        <motion.div
          className="fixed left-0 top-0 z-[100] h-0.5 w-full origin-left bg-primary"
          initial={{ scaleX: 0, opacity: 1 }}
          animate={{
            scaleX: prefersReducedMotion ? 0.5 : 0.8,
            transition: { duration: prefersReducedMotion ? 0 : 4, ease: "easeOut" },
          }}
          exit={{ scaleX: 1, opacity: 0, transition: { duration: prefersReducedMotion ? 0 : 0.3 } }}
        />
      )}
    </AnimatePresence>
  );
}
