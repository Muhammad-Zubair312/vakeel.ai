import { ScrollReveal } from "@/components/shared/scroll-reveal";

const STATS = [
  { value: "7M+", label: "Opinions indexed" },
  { value: "2.9s", label: "Avg. response time" },
  { value: "85%", label: "Benchmark accuracy" },
  { value: "100%", label: "Circuit split detection" },
];

export function SocialProof() {
  return (
    <section className="relative overflow-hidden border-b border-border bg-surface/30 py-20">
      <div
        aria-hidden="true"
        className="absolute inset-0 opacity-[0.15] [background-image:linear-gradient(hsl(var(--border))_1px,transparent_1px),linear-gradient(90deg,hsl(var(--border))_1px,transparent_1px)] [background-size:48px_48px]"
      />
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-gradient-to-b from-background via-transparent to-background"
      />

      <div className="relative mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <ScrollReveal className="grid grid-cols-2 gap-8 text-center lg:grid-cols-4">
          {STATS.map((stat) => (
            <div key={stat.label}>
              <p className="font-mono-citation text-3xl font-semibold text-foreground sm:text-4xl">
                {stat.value}
              </p>
              <p className="mt-2 text-sm text-muted-foreground">
                {stat.label}
              </p>
            </div>
          ))}
        </ScrollReveal>
      </div>
    </section>
  );
}
