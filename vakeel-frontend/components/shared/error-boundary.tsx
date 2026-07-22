"use client";

import * as React from "react";
import { AlertTriangle, RotateCcw } from "lucide-react";
import { Button } from "@/components/ui/button";

export interface ErrorBoundaryProps {
  children: React.ReactNode;
  fallbackTitle?: string;
}

interface ErrorBoundaryState {
  hasError: boolean;
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false };

  static getDerivedStateFromError(): ErrorBoundaryState {
    return { hasError: true };
  }

  componentDidCatch(error: unknown) {
    // eslint-disable-next-line no-console -- surfacing render errors during development
    console.error("Vakeel.ai render error:", error);
  }

  handleRetry = () => {
    this.setState({ hasError: false });
  };

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex h-full flex-col items-center justify-center gap-3 p-8 text-center">
          <span className="flex h-12 w-12 items-center justify-center rounded-lg bg-error/10 text-error">
            <AlertTriangle className="h-6 w-6" />
          </span>
          <h2 className="text-base font-semibold text-foreground">
            {this.props.fallbackTitle ?? "Something went wrong"}
          </h2>
          <p className="max-w-sm text-sm text-muted-foreground">
            This section hit an unexpected error. Your other data is safe — try again.
          </p>
          <Button variant="outline" size="sm" onClick={this.handleRetry}>
            <RotateCcw className="h-3.5 w-3.5" />
            Try again
          </Button>
        </div>
      );
    }

    return this.props.children;
  }
}
