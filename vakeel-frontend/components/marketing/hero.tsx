import Link from "next/link";
import { ArrowRight, PlayCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { GraphBackground } from "@/components/shared/graph-background";
import { DemoCard } from "@/components/marketing/demo-card";

export function Hero() {
  return (
    <section className="relative isolate overflow-hidden border-b border-border bg-background">
      <GraphBackground />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-gradient-to-b from-background/20 via-background/60 to-background"
      />

      <div className="relative mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-4 py-24 sm:px-6 sm:py-32 lg:grid-cols-2 lg:gap-8 lg:px-8 lg:py-40">
        <div className="max-w-xl">
          <span className="inline-flex items-center rounded-full border border-border bg-surface/80 px-3 py-1 text-xs font-medium text-muted-foreground">
            Built for US Immigration Law
          </span>

          <h1 className="mt-6 text-4xl font-semibold leading-[1.1] tracking-tight text-foreground sm:text-5xl lg:text-6xl">
            Immigration Research That Thinks in Precedents
          </h1>

          <p className="mt-6 text-lg leading-relaxed text-muted-foreground">
            Vakeel.ai traces BIA decisions through circuit courts to current
            USCIS policy — multi-hop reasoning that flat search
            architecturally cannot do.
          </p>

          <div className="mt-10 flex flex-col gap-3 sm:flex-row sm:items-center">
            <Button size="lg" className="group" asChild>
              <Link href="/signup">
                Start Free Trial
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>
            </Button>
            <Button size="lg" variant="ghost" asChild>
              <Link href="#how-it-works">
                <PlayCircle className="h-4 w-4" />
                See How It Works
              </Link>
            </Button>
          </div>

          <p className="mt-6 text-xs text-muted-foreground">
            No credit card required &middot; Full BIA + Circuit + USCIS
            coverage &middot; SOC 2 in progress
          </p>
        </div>

        <div className="relative hidden h-[420px] items-center justify-center lg:flex">
          <div className="absolute h-72 w-72 rounded-full bg-primary/10 blur-3xl" />
          <DemoCard />
        </div>

        <div className="flex justify-center lg:hidden">
          <DemoCard className="w-full max-w-sm" />
        </div>
      </div>
    </section>
  );
}
