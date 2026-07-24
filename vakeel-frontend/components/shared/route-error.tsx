"use client";

import * as React from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface RouteErrorProps {
  error: Error & { digest?: string };
  reset: () => void;
  title?: string;
}

export function RouteError({ error, reset, title = "Something went wrong" }: RouteErrorProps) {
  React.useEffect(() => {
    // eslint-disable-next-line no-console -- surfacing route render errors during development
    console.error("Vakeel.ai route error:", error);
  }, [error]);

  return (
    <div className="flex h-full min-h-[60vh] flex-col items-center justify-center gap-3 p-8 text-center">
      <span className="flex h-12 w-12 items-center justify-center rounded-lg bg-error/10 text-error">
        <AlertTriangle className="h-6 w-6" />
      </span>
      <h2 className="text-base font-semibold text-foreground">{title}</h2>
      <p className="max-w-sm text-sm text-muted-foreground">
        This page hit an unexpected error. Your data is safe — try again.
      </p>
      <Button variant="outline" size="sm" onClick={reset}>
        <RotateCcw className="h-3.5 w-3.5" />
        Try again
      </Button>
    </div>
  );
}
