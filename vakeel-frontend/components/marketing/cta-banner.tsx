"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { ArrowRight } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ScrollReveal } from "@/components/shared/scroll-reveal";

const ctaSchema = z.object({
  email: z.string().min(1, "Email is required").email("Enter a valid email"),
});

type CtaFormValues = z.infer<typeof ctaSchema>;

export function CtaBanner() {
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<CtaFormValues>({
    resolver: zodResolver(ctaSchema),
    defaultValues: { email: "" },
  });

  async function onSubmit(values: CtaFormValues) {
    await new Promise((resolve) => setTimeout(resolve, 400));
    toast.success("You're on the list", {
      description: `We'll send setup instructions to ${values.email}.`,
    });
    reset();
  }

  return (
    <section className="relative overflow-hidden border-b border-border bg-surface/40">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-1/2 top-1/2 h-72 w-[36rem] -translate-x-1/2 -translate-y-1/2 rounded-full bg-gradient-to-r from-primary/15 via-secondary/15 to-primary/15 blur-3xl"
      />
      <div className="relative mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <ScrollReveal className="mx-auto flex max-w-2xl flex-col items-center rounded-2xl border border-border bg-background px-6 py-14 text-center shadow-panel sm:px-12">
          <h2 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            Start researching in 60 seconds
          </h2>
          <p className="mt-3 text-sm text-muted-foreground">
            No credit card required for trial.
          </p>

          <form
            onSubmit={handleSubmit(onSubmit)}
            noValidate
            className="mt-8 flex w-full max-w-sm flex-col gap-2 sm:flex-row sm:items-start"
          >
            <div className="flex-1 text-left">
              <Input
                type="email"
                placeholder="you@firm.com"
                aria-label="Work email"
                aria-invalid={errors.email ? "true" : "false"}
                {...register("email")}
              />
              {errors.email && (
                <p className="mt-1.5 text-xs text-error">
                  {errors.email.message}
                </p>
              )}
            </div>
            <Button type="submit" disabled={isSubmitting} className="shrink-0">
              Get Started
              <ArrowRight className="h-4 w-4" />
            </Button>
          </form>
        </ScrollReveal>
      </div>
    </section>
  );
}
