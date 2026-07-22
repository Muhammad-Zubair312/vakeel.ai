"use client";

import * as React from "react";
import Link from "next/link";
import { Check } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Switch } from "@/components/ui/switch";
import { ScrollReveal } from "@/components/shared/scroll-reveal";
import { cn } from "@/lib/utils";

interface Plan {
  name: string;
  monthlyPrice: number | null;
  description: string;
  features: string[];
  cta: string;
  highlighted?: boolean;
}

const PLANS: Plan[] = [
  {
    name: "Solo",
    monthlyPrice: 199,
    description: "For solo practitioners and small caseloads.",
    features: [
      "100 research queries / month",
      "Full citation verification",
      "Circuit split detection",
      "1 user seat",
      "Email support",
    ],
    cta: "Start Free Trial",
  },
  {
    name: "Firm",
    monthlyPrice: 399,
    description: "For firms that need shared research and history.",
    features: [
      "500 research queries / month",
      "Everything in Solo",
      "Context graph visualization",
      "Up to 10 user seats",
      "Firm-wide query history",
      "Priority support",
    ],
    cta: "Start Free Trial",
    highlighted: true,
  },
  {
    name: "Enterprise",
    monthlyPrice: null,
    description: "For large firms with custom compliance needs.",
    features: [
      "Unlimited queries",
      "Fine-tuning on firm precedent",
      "SSO + audit logs",
      "Dedicated account manager",
      "Custom SLA",
    ],
    cta: "Contact Sales",
  },
];

const ANNUAL_DISCOUNT = 0.2;

export function Pricing() {
  const [annual, setAnnual] = React.useState(false);

  return (
    <section id="pricing" className="border-b border-border bg-background py-24 sm:py-28">
      <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
        <ScrollReveal className="mx-auto max-w-2xl text-center">
          <span className="text-xs font-medium uppercase tracking-wide text-primary">
            Pricing
          </span>
          <h2 className="mt-3 text-3xl font-semibold tracking-tight text-foreground sm:text-4xl">
            Priced for what an hour of your time is worth
          </h2>
        </ScrollReveal>

        <div className="mt-10 flex items-center justify-center gap-3">
          <span
            className={cn(
              "text-sm",
              !annual ? "text-foreground" : "text-muted-foreground"
            )}
          >
            Monthly
          </span>
          <Switch
            checked={annual}
            onCheckedChange={setAnnual}
            aria-label="Toggle annual billing"
          />
          <span
            className={cn(
              "flex items-center gap-2 text-sm",
              annual ? "text-foreground" : "text-muted-foreground"
            )}
          >
            Annual
            <Badge variant="secondary" className="text-[10px]">
              Save 20%
            </Badge>
          </span>
        </div>

        <div className="mt-12 grid grid-cols-1 gap-6 lg:grid-cols-3">
          {PLANS.map((plan) => {
            const price =
              plan.monthlyPrice === null
                ? null
                : annual
                  ? Math.round(plan.monthlyPrice * (1 - ANNUAL_DISCOUNT))
                  : plan.monthlyPrice;

            return (
              <ScrollReveal key={plan.name}>
                <div
                  className={cn(
                    "relative flex h-full flex-col rounded-xl border bg-surface p-8",
                    plan.highlighted
                      ? "border-secondary shadow-glow-purple"
                      : "border-border"
                  )}
                >
                  {plan.highlighted && (
                    <Badge className="absolute -top-3 left-1/2 -translate-x-1/2 bg-secondary text-secondary-foreground hover:bg-secondary">
                      Most Popular
                    </Badge>
                  )}

                  <h3 className="text-lg font-semibold text-foreground">
                    {plan.name}
                  </h3>
                  <p className="mt-1 text-sm text-muted-foreground">
                    {plan.description}
                  </p>

                  <div className="mt-6 flex items-baseline gap-1">
                    {price === null ? (
                      <span className="text-4xl font-semibold text-foreground">
                        Custom
                      </span>
                    ) : (
                      <>
                        <span className="text-4xl font-semibold text-foreground">
                          ${price}
                        </span>
                        <span className="text-sm text-muted-foreground">
                          /mo{annual ? ", billed annually" : ""}
                        </span>
                      </>
                    )}
                  </div>

                  <ul className="mt-8 flex-1 space-y-3">
                    {plan.features.map((feature) => (
                      <li key={feature} className="flex items-start gap-2.5">
                        <Check className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                        <span className="text-sm text-muted-foreground">
                          {feature}
                        </span>
                      </li>
                    ))}
                  </ul>

                  <Button
                    className="mt-8"
                    variant={plan.highlighted ? "default" : "outline"}
                    asChild
                  >
                    <Link href={plan.name === "Enterprise" ? "/contact" : "/signup"}>
                      {plan.cta}
                    </Link>
                  </Button>
                </div>
              </ScrollReveal>
            );
          })}
        </div>
      </div>
    </section>
  );
}
