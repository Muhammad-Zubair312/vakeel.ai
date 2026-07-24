import Link from "next/link";
import { ArrowRight, PlayCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { GraphBackground } from "@/components/shared/graph-background";
import { DemoCard } from "@/components/marketing/demo-card";

const TRUST_ITEMS = [
  "No credit card required",
  "Full BIA + Circuit + USCIS coverage",
  "SOC 2 in progress",
];

export function Hero() {
  return (
    <section className="relative isolate overflow-hidden border-b border-border bg-background">
      <GraphBackground />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-gradient-to-b from-background/20 via-background/60 to-background"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -left-40 top-16 h-[28rem] w-[28rem] rounded-full bg-primary/15 blur-[110px]"
      />

      <div className="relative mx-auto max-w-7xl px-4 py-24 sm:px-6 sm:py-32 lg:px-8 lg:py-40">
        <div className="grid grid-cols-1 items-center gap-12 lg:grid-cols-2 lg:gap-8">
          <div className="max-w-xl">
            <span className="inline-flex items-center rounded-full border border-border bg-surface/80 px-3 py-1 text-xs font-medium text-muted-foreground">
              Built for US Immigration Law
            </span>

            <h1 className="mt-6 text-4xl font-semibold leading-[1.1] tracking-tight text-foreground sm:text-5xl lg:text-6xl">
              Immigration Research That Thinks in Precedents
            </h1>

            <p className="mt-6 text-lg leading-relaxed text-foreground/80">
              Vakeel.ai traces BIA decisions through circuit courts to current
              USCIS policy — multi-hop reasoning that flat search
              architecturally cannot do.
            </p>

            <div className="mt-10 flex flex-col gap-3 sm:flex-row sm:items-center">
              <Button
                size="lg"
                className="group transition-shadow duration-300 hover:shadow-button-glow"
                asChild
              >
                <Link href="/signup">
                  Start Free Trial
                  <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
                </Link>
              </Button>
              <Button size="lg" variant="ghost" className="group/link" asChild>
                <Link href="#how-it-works">
                  <PlayCircle className="h-4 w-4" />
                  <span className="relative">
                    See How It Works
                    <span className="absolute -bottom-0.5 left-0 h-px w-0 bg-foreground transition-all duration-300 group-hover/link:w-full" />
                  </span>
                </Link>
              </Button>
            </div>

            <div className="mt-6 flex flex-wrap items-center gap-2">
              {TRUST_ITEMS.map((item) => (
                <span
                  key={item}
                  className="inline-flex items-center rounded-full border border-border bg-surface/60 px-3 py-1 text-xs text-muted-foreground"
                >
                  {item}
                </span>
              ))}
            </div>
          </div>

          {/* Desktop: card sits in the grid's right column, fully visible and
              vertically centered with the hero text. */}
          <div className="hidden justify-center lg:flex">
            <div className="relative">
              <div
                aria-hidden="true"
                className="absolute -inset-10 -z-10 rounded-[2rem] bg-gradient-to-br from-primary/30 via-secondary/25 to-transparent blur-3xl"
              />
              <DemoCard tilt />
            </div>
          </div>
        </div>
      </div>

      {/* Mobile / tablet: card shown fully below the hero text, no clipping,
          full width, no rotation. */}
      <div className="relative mx-auto flex max-w-7xl justify-center px-4 pb-20 sm:px-6 lg:hidden">
        <DemoCard className="w-full max-w-sm" />
      </div>
    </section>
  );
}
