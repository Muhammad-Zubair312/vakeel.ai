"use client";

import * as React from "react";
import Link from "next/link";
import dynamic from "next/dynamic";
import { BookOpen, Copy, Eye, EyeOff, RefreshCw } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useApiKeyStore } from "@/lib/store";

// recharts was the single biggest contributor to /settings being the
// heaviest route in the app (348 kB first load, per `npm run analyze`) —
// this is the only tab that uses it, so code-split it out the same way as
// the research page's D3 graph.
const ApiUsageChart = dynamic(
  () => import("@/components/settings/api-usage-chart").then((m) => m.ApiUsageChart),
  { ssr: false }
);

function maskKey(key: string) {
  if (key.length < 8) return key;
  return `${key.slice(0, 12)}${"•".repeat(12)}${key.slice(-4)}`;
}

export function ApiAccessTab() {
  const apiKey = useApiKeyStore((s) => s.apiKey);
  const regenerate = useApiKeyStore((s) => s.regenerate);
  const ensureApiKey = useApiKeyStore((s) => s.ensureApiKey);
  const [revealed, setRevealed] = React.useState(false);
  const [confirmOpen, setConfirmOpen] = React.useState(false);

  React.useEffect(() => {
    ensureApiKey();
  }, [ensureApiKey]);

  function handleCopy() {
    navigator.clipboard
      .writeText(apiKey)
      .then(() => toast.success("API key copied"))
      .catch(() => toast.error("Couldn't copy API key"));
  }

  function handleRegenerate() {
    regenerate();
    setRevealed(false);
    setConfirmOpen(false);
    toast.success("API key regenerated", {
      description: "Update any integrations using the old key.",
    });
  }

  return (
    <div className="max-w-3xl space-y-8">
      <section className="space-y-3">
        <h3 className="text-sm font-semibold text-foreground">API key</h3>
        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-surface p-3">
          <code className="flex-1 font-mono-citation text-sm text-foreground">
            {apiKey ? (revealed ? apiKey : maskKey(apiKey)) : "Generating…"}
          </code>
          <Button
            variant="ghost"
            size="icon"
            className="h-8 w-8"
            onClick={() => setRevealed((v) => !v)}
            aria-label={revealed ? "Hide API key" : "Reveal API key"}
          >
            {revealed ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
          </Button>
          <Button variant="ghost" size="icon" className="h-8 w-8" onClick={handleCopy} aria-label="Copy API key">
            <Copy className="h-4 w-4" />
          </Button>
        </div>
        <Button variant="outline" size="sm" onClick={() => setConfirmOpen(true)}>
          <RefreshCw className="h-3.5 w-3.5" />
          Regenerate API Key
        </Button>
      </section>

      <section className="space-y-3">
        <h3 className="text-sm font-semibold text-foreground">Usage — queries per day</h3>
        <ApiUsageChart />
      </section>

      <section>
        <Link
          href="/docs"
          className="inline-flex items-center gap-1.5 text-sm text-primary hover:underline"
        >
          <BookOpen className="h-3.5 w-3.5" />
          View API documentation
        </Link>
      </section>

      <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Regenerate API key?</DialogTitle>
            <DialogDescription>
              The current key will stop working immediately. Any integrations using it
              will need to be updated with the new key.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setConfirmOpen(false)}>
              Cancel
            </Button>
            <Button variant="destructive" onClick={handleRegenerate}>
              Regenerate
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
