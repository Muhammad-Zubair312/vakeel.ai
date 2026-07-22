"use client";

import * as React from "react";
import { useSession } from "next-auth/react";
import { AlertTriangle, Download, Loader2, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { api } from "@/lib/api";
import type { BillingHistoryItem, SubscriptionTier } from "@/lib/types";

const PLAN_DETAILS: Record<SubscriptionTier, { name: string; price: number | null; queryLimit: number | null }> = {
  solo: { name: "Solo", price: 199, queryLimit: 500 },
  firm: { name: "Firm", price: 399, queryLimit: 2000 },
  enterprise: { name: "Enterprise", price: null, queryLimit: null },
};

const NEXT_TIER: Record<SubscriptionTier, SubscriptionTier | null> = {
  solo: "firm",
  firm: "enterprise",
  enterprise: null,
};

function buildBillingHistory(price: number | null): BillingHistoryItem[] {
  if (price === null) return [];
  const now = new Date();
  return [0, 1, 2].map((monthsAgo) => {
    const date = new Date(now.getFullYear(), now.getMonth() - monthsAgo, 1);
    return {
      id: `inv_${date.getFullYear()}${String(date.getMonth() + 1).padStart(2, "0")}`,
      date: date.toISOString(),
      amount: price,
      invoice_url: "#",
    };
  });
}

export function BillingTab() {
  const { data: session } = useSession();
  const [cancelOpen, setCancelOpen] = React.useState(false);
  const [isCancelling, setIsCancelling] = React.useState(false);
  const [isUpgrading, setIsUpgrading] = React.useState(false);

  const tier = session?.subscription_tier ?? "solo";
  const plan = PLAN_DETAILS[tier];
  const nextTier = NEXT_TIER[tier];
  const queriesUsed = 247;
  const billingHistory = buildBillingHistory(plan.price);

  async function handleUpgrade() {
    if (!nextTier) return;
    setIsUpgrading(true);
    try {
      const checkout = await api.billing.createCheckoutSession(nextTier);
      window.location.href = checkout.url;
    } catch {
      toast.error("Couldn't start checkout", {
        description: "Please try again in a moment.",
      });
      setIsUpgrading(false);
    }
  }

  async function handleCancelSubscription() {
    setIsCancelling(true);
    try {
      await api.billing.cancelSubscription();
      toast.success("Subscription cancelled");
      setCancelOpen(false);
    } catch {
      toast.error("Couldn't cancel subscription", {
        description: "Please try again or contact support.",
      });
    } finally {
      setIsCancelling(false);
    }
  }

  return (
    <div className="max-w-3xl space-y-8">
      <section className="rounded-lg border border-secondary/40 bg-secondary/5 p-5 shadow-glow-purple">
        <div className="flex items-center justify-between">
          <div>
            <Badge className="bg-secondary text-secondary-foreground hover:bg-secondary">Current plan</Badge>
            <h3 className="mt-2 text-lg font-semibold text-foreground">{plan.name}</h3>
            <p className="text-sm text-muted-foreground">
              {plan.price !== null ? `$${plan.price}/mo` : "Custom pricing"}
            </p>
          </div>
          {nextTier && (
            <Button onClick={handleUpgrade} disabled={isUpgrading}>
              {isUpgrading ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Sparkles className="h-3.5 w-3.5" />
              )}
              Upgrade Plan
            </Button>
          )}
        </div>

        {plan.queryLimit && (
          <div className="mt-4 border-t border-border pt-4">
            <div className="flex items-center justify-between text-xs text-muted-foreground">
              <span>
                {queriesUsed} / {plan.queryLimit} queries this month
              </span>
              <span>{Math.round((queriesUsed / plan.queryLimit) * 100)}%</span>
            </div>
            <Progress value={(queriesUsed / plan.queryLimit) * 100} className="mt-2 h-1.5" />
          </div>
        )}
      </section>

      {billingHistory.length > 0 && (
        <section className="space-y-3">
          <h3 className="text-sm font-semibold text-foreground">Billing history</h3>
          <div className="rounded-lg border border-border bg-surface">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Date</TableHead>
                  <TableHead>Amount</TableHead>
                  <TableHead className="text-right">Invoice</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {billingHistory.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="text-muted-foreground">
                      {new Date(item.date).toLocaleDateString(undefined, {
                        year: "numeric",
                        month: "long",
                        day: "numeric",
                      })}
                    </TableCell>
                    <TableCell className="text-foreground">${item.amount.toFixed(2)}</TableCell>
                    <TableCell className="text-right">
                      <a
                        href={item.invoice_url}
                        className="inline-flex items-center gap-1 text-xs text-primary hover:underline"
                      >
                        <Download className="h-3 w-3" />
                        PDF
                      </a>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </section>
      )}

      <section className="border-t border-border pt-6">
        <Button variant="outline" className="border-error/40 text-error hover:bg-error/10 hover:text-error" onClick={() => setCancelOpen(true)}>
          Cancel subscription
        </Button>
      </section>

      <Dialog open={cancelOpen} onOpenChange={setCancelOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2 text-error">
              <AlertTriangle className="h-4 w-4" />
              Cancel your subscription?
            </DialogTitle>
            <DialogDescription>
              You&rsquo;ll lose access to research queries at the end of your current
              billing period. This can&rsquo;t be undone from this screen.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setCancelOpen(false)}>
              Keep subscription
            </Button>
            <Button
              variant="destructive"
              disabled={isCancelling}
              onClick={handleCancelSubscription}
            >
              {isCancelling && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
              Yes, cancel
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
