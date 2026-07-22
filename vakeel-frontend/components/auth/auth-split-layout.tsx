import Link from "next/link";
import { Scale } from "lucide-react";
import { GraphBackground } from "@/components/shared/graph-background";
import { AuthHighlightPanel } from "@/components/auth/auth-highlight-panel";

export interface AuthSplitLayoutProps {
  children: React.ReactNode;
  formWidthClassName?: string;
}

export function AuthSplitLayout({
  children,
  formWidthClassName = "max-w-sm",
}: AuthSplitLayoutProps) {
  return (
    <div className="grid min-h-screen grid-cols-1 lg:grid-cols-2">
      <div className="flex flex-col justify-between px-6 py-10 sm:px-12 lg:px-16">
        <Link href="/" className="flex items-center gap-2">
          <Scale className="h-5 w-5 text-primary" />
          <span className="text-base font-semibold tracking-tight text-foreground">
            Vakeel<span className="text-primary">.ai</span>
          </span>
        </Link>

        <div className={`mx-auto w-full ${formWidthClassName}`}>{children}</div>

        <p className="text-center text-xs text-muted-foreground lg:text-left">
          &copy; {new Date().getFullYear()} Vakeel.ai. All rights reserved.
        </p>
      </div>

      <div className="relative hidden overflow-hidden border-l border-border bg-surface lg:block">
        <GraphBackground />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-gradient-to-t from-background via-background/40 to-background/80"
        />
        <AuthHighlightPanel />
      </div>
    </div>
  );
}
