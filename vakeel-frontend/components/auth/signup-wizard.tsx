"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { signIn } from "next-auth/react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight, Check, Loader2, Scale } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { signupRequest } from "@/lib/api";
import type { SubscriptionTier, UserRole } from "@/lib/types";

const step1Schema = z
  .object({
    email: z.string().min(1, "Email is required").email("Enter a valid email"),
    password: z.string().min(10, "Password must be at least 10 characters"),
    confirmPassword: z.string().min(1, "Please confirm your password"),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

const step2Schema = z.object({
  fullName: z.string().min(1, "Full name is required"),
  firmName: z.string().min(1, "Firm name is required"),
  role: z.enum(["attorney", "paralegal", "admin"], {
    error: "Select a role",
  }),
});

const step3Schema = z.object({
  subscriptionTier: z.enum(["solo", "firm", "enterprise"], {
    error: "Select a plan",
  }),
});

// Cross-field refinements (like the password match check) only run once every
// field in the object parses cleanly — so validating this against the whole
// schema mid-wizard would silently skip it while later steps are still empty.
// Each step is therefore validated against its own schema in `goNext`, and
// this combined schema is only used to type the form and as the final
// pre-submit safety net once every field is populated.
const signupSchema = z
  .object({
    email: z.string().min(1, "Email is required").email("Enter a valid email"),
    password: z.string().min(10, "Password must be at least 10 characters"),
    confirmPassword: z.string().min(1, "Please confirm your password"),
    fullName: z.string().min(1, "Full name is required"),
    firmName: z.string().min(1, "Firm name is required"),
    role: z.enum(["attorney", "paralegal", "admin"], {
      error: "Select a role",
    }),
    subscriptionTier: z.enum(["solo", "firm", "enterprise"], {
      error: "Select a plan",
    }),
  })
  .refine((data) => data.password === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type SignupFormValues = z.infer<typeof signupSchema>;

const STEP_FIELDS: (keyof SignupFormValues)[][] = [
  ["email", "password", "confirmPassword"],
  ["fullName", "firmName", "role"],
  ["subscriptionTier"],
];

const STEP_SCHEMAS = [step1Schema, step2Schema, step3Schema];

const STEPS = [
  { label: "Account" },
  { label: "About you" },
  { label: "Plan" },
];

const ROLE_OPTIONS: { value: UserRole; label: string; description: string }[] = [
  { value: "attorney", label: "Attorney", description: "Full research access" },
  { value: "paralegal", label: "Paralegal", description: "Research + drafting support" },
  { value: "admin", label: "Admin", description: "Manages firm & billing" },
];

const TIER_OPTIONS: {
  value: SubscriptionTier;
  name: string;
  price: string;
  description: string;
  highlighted?: boolean;
}[] = [
  { value: "solo", name: "Solo", price: "$199/mo", description: "Solo practitioners" },
  {
    value: "firm",
    name: "Firm",
    price: "$399/mo",
    description: "Shared research & history",
    highlighted: true,
  },
  { value: "enterprise", name: "Enterprise", price: "Custom", description: "Large firms" },
];

export function SignupWizard() {
  const router = useRouter();
  const [step, setStep] = React.useState(0);
  const [direction, setDirection] = React.useState(1);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const prefersReducedMotion = useReducedMotion();

  const {
    register,
    handleSubmit,
    getValues,
    setError,
    clearErrors,
    watch,
    setValue,
    formState: { errors },
  } = useForm<SignupFormValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: {
      email: "",
      password: "",
      confirmPassword: "",
      fullName: "",
      firmName: "",
      role: undefined,
      subscriptionTier: "firm",
    },
  });

  const isLastStep = step === STEPS.length - 1;
  const progress = ((step + 1) / STEPS.length) * 100;

  async function goNext() {
    const fields = STEP_FIELDS[step];
    const result = STEP_SCHEMAS[step].safeParse(getValues());

    clearErrors(fields);
    if (!result.success) {
      for (const issue of result.error.issues) {
        const field = issue.path[0] as keyof SignupFormValues;
        setError(field, { type: "manual", message: issue.message });
      }
      return;
    }

    setDirection(1);
    setStep((s) => Math.min(s + 1, STEPS.length - 1));
  }

  function goBack() {
    setDirection(-1);
    setStep((s) => Math.max(s - 1, 0));
  }

  async function onSubmit(values: SignupFormValues) {
    setIsSubmitting(true);
    try {
      // Demo/dev mode: Stripe isn't configured, so skip checkout entirely —
      // create the account on the selected tier and drop the user straight
      // into the app instead of redirecting out to a checkout session.
      await signupRequest({
        email: values.email,
        password: values.password,
        full_name: values.fullName,
        firm_name: values.firmName,
        role: values.role,
        subscription_tier: values.subscriptionTier,
      });

      const result = await signIn("credentials", {
        email: values.email,
        password: values.password,
        redirect: false,
      });

      if (!result || result.error) {
        throw new Error("Sign-in after signup failed");
      }

      toast.success("Free trial activated — no payment required for demo");
      router.push("/research");
    } catch {
      toast.error("We couldn't create your account", {
        description: "Please try again in a moment.",
      });
      setIsSubmitting(false);
    }
  }

  const selectedRole = watch("role");
  const selectedTier = watch("subscriptionTier");

  return (
    <div className="mx-auto w-full max-w-lg px-6 py-12 sm:py-16">
      <Link href="/" className="flex items-center justify-center gap-2">
        <Scale className="h-5 w-5 text-primary" />
        <span className="text-base font-semibold tracking-tight text-foreground">
          Vakeel<span className="text-primary">.ai</span>
        </span>
      </Link>

      <div className="mt-10">
        <div className="flex items-center justify-between text-xs text-muted-foreground">
          <span>
            Step {step + 1} of {STEPS.length} &middot; {STEPS[step].label}
          </span>
          <span>{Math.round(progress)}%</span>
        </div>
        <Progress value={progress} className="mt-2 h-1.5" />
      </div>

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-10">
        <AnimatePresence mode="wait" custom={direction}>
          <motion.div
            key={step}
            custom={direction}
            initial={prefersReducedMotion ? undefined : { opacity: 0, x: direction * 24 }}
            animate={prefersReducedMotion ? undefined : { opacity: 1, x: 0 }}
            exit={prefersReducedMotion ? undefined : { opacity: 0, x: direction * -24 }}
            transition={{ duration: 0.25, ease: "easeOut" }}
          >
            {step === 0 && (
              <div className="space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="email">Email</Label>
                  <Input
                    id="email"
                    type="email"
                    autoComplete="email"
                    placeholder="you@firm.com"
                    aria-invalid={errors.email ? "true" : "false"}
                    {...register("email")}
                  />
                  {errors.email && (
                    <p className="text-xs text-error">{errors.email.message}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="password">Password</Label>
                  <Input
                    id="password"
                    type="password"
                    autoComplete="new-password"
                    placeholder="••••••••"
                    aria-invalid={errors.password ? "true" : "false"}
                    {...register("password")}
                  />
                  {errors.password && (
                    <p className="text-xs text-error">{errors.password.message}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="confirmPassword">Confirm password</Label>
                  <Input
                    id="confirmPassword"
                    type="password"
                    autoComplete="new-password"
                    placeholder="••••••••"
                    aria-invalid={errors.confirmPassword ? "true" : "false"}
                    {...register("confirmPassword")}
                  />
                  {errors.confirmPassword && (
                    <p className="text-xs text-error">
                      {errors.confirmPassword.message}
                    </p>
                  )}
                </div>
              </div>
            )}

            {step === 1 && (
              <div className="space-y-4">
                <div className="space-y-1.5">
                  <Label htmlFor="fullName">Full name</Label>
                  <Input
                    id="fullName"
                    autoComplete="name"
                    placeholder="Jane Rivera"
                    aria-invalid={errors.fullName ? "true" : "false"}
                    {...register("fullName")}
                  />
                  {errors.fullName && (
                    <p className="text-xs text-error">{errors.fullName.message}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label htmlFor="firmName">Firm name</Label>
                  <Input
                    id="firmName"
                    autoComplete="organization"
                    placeholder="Rivera Immigration Law"
                    aria-invalid={errors.firmName ? "true" : "false"}
                    {...register("firmName")}
                  />
                  {errors.firmName && (
                    <p className="text-xs text-error">{errors.firmName.message}</p>
                  )}
                </div>

                <div className="space-y-1.5">
                  <Label>Role</Label>
                  <RadioGroup
                    value={selectedRole}
                    onValueChange={(value) =>
                      setValue("role", value as UserRole, { shouldValidate: true })
                    }
                    className="grid grid-cols-1 gap-2 sm:grid-cols-3"
                  >
                    {ROLE_OPTIONS.map((option) => {
                      const isSelected = selectedRole === option.value;
                      return (
                        <label
                          key={option.value}
                          htmlFor={`role-${option.value}`}
                          className={`flex cursor-pointer flex-col gap-1 rounded-lg border p-3 transition-colors ${
                            isSelected
                              ? "border-primary bg-primary/5"
                              : "border-border bg-surface hover:border-muted-foreground/30"
                          }`}
                        >
                          <div className="flex items-center gap-2">
                            <RadioGroupItem value={option.value} id={`role-${option.value}`} />
                            <span className="text-sm font-medium text-foreground">
                              {option.label}
                            </span>
                          </div>
                          <span className="text-xs text-muted-foreground">
                            {option.description}
                          </span>
                        </label>
                      );
                    })}
                  </RadioGroup>
                  {errors.role && (
                    <p className="text-xs text-error">{errors.role.message}</p>
                  )}
                </div>
              </div>
            )}

            {step === 2 && (
              <div className="space-y-4">
                <RadioGroup
                  value={selectedTier}
                  onValueChange={(value) =>
                    setValue("subscriptionTier", value as SubscriptionTier, {
                      shouldValidate: true,
                    })
                  }
                  className="grid grid-cols-1 gap-3 sm:grid-cols-3"
                >
                  {TIER_OPTIONS.map((tier) => {
                    const isSelected = selectedTier === tier.value;
                    return (
                      <label
                        key={tier.value}
                        htmlFor={`tier-${tier.value}`}
                        className={`relative flex cursor-pointer flex-col gap-2 rounded-lg border p-4 transition-colors ${
                          tier.highlighted ? "pt-6" : ""
                        } ${
                          isSelected
                            ? "border-primary bg-primary/5"
                            : "border-border bg-surface hover:border-muted-foreground/30"
                        }`}
                      >
                        {tier.highlighted && (
                          <span className="absolute -top-2.5 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-secondary px-2 py-0.5 text-[10px] font-semibold text-secondary-foreground">
                            Most Popular
                          </span>
                        )}
                        <div className="flex items-center gap-2">
                          <RadioGroupItem value={tier.value} id={`tier-${tier.value}`} />
                          <span className="text-sm font-semibold text-foreground">
                            {tier.name}
                          </span>
                        </div>
                        <span className="text-lg font-semibold text-foreground">
                          {tier.price}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {tier.description}
                        </span>
                      </label>
                    );
                  })}
                </RadioGroup>
                {errors.subscriptionTier && (
                  <p className="text-xs text-error">{errors.subscriptionTier.message}</p>
                )}
              </div>
            )}
          </motion.div>
        </AnimatePresence>

        <div className="mt-8 flex items-center justify-between gap-3">
          {step > 0 ? (
            <Button type="button" variant="ghost" onClick={goBack} disabled={isSubmitting}>
              <ArrowLeft className="h-4 w-4" />
              Back
            </Button>
          ) : (
            <span />
          )}

          {isLastStep ? (
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Check className="h-4 w-4" />
              )}
              Continue to checkout
            </Button>
          ) : (
            <Button type="button" onClick={goNext}>
              Continue
              <ArrowRight className="h-4 w-4" />
            </Button>
          )}
        </div>
      </form>

      <p className="mt-8 text-center text-sm text-muted-foreground">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-primary hover:underline">
          Log in
        </Link>
      </p>
    </div>
  );
}
