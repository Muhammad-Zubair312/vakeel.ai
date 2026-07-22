"use client";

import { useSession } from "next-auth/react";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ProfileTab } from "@/components/settings/profile-tab";
import { FirmTab } from "@/components/settings/firm-tab";
import { BillingTab } from "@/components/settings/billing-tab";
import { ApiAccessTab } from "@/components/settings/api-access-tab";
import { PreferencesTab } from "@/components/settings/preferences-tab";

export function SettingsPageClient() {
  const { data: session } = useSession();
  const isAdmin = session?.role === "admin";
  const hasApiAccess = session?.subscription_tier === "firm" || session?.subscription_tier === "enterprise";

  return (
    <div>
      <h1 className="mb-6 text-lg font-semibold text-foreground">Settings</h1>

      <Tabs defaultValue="profile">
        <TabsList className="max-w-full justify-start overflow-x-auto">
          <TabsTrigger value="profile" className="shrink-0">Profile</TabsTrigger>
          {isAdmin && <TabsTrigger value="firm" className="shrink-0">Firm Settings</TabsTrigger>}
          <TabsTrigger value="billing" className="shrink-0">Subscription &amp; Billing</TabsTrigger>
          {hasApiAccess && <TabsTrigger value="api" className="shrink-0">API Access</TabsTrigger>}
          <TabsTrigger value="preferences" className="shrink-0">Preferences</TabsTrigger>
        </TabsList>

        <TabsContent value="profile" className="pt-6">
          <ProfileTab />
        </TabsContent>

        {isAdmin && (
          <TabsContent value="firm" className="pt-6">
            <FirmTab />
          </TabsContent>
        )}

        <TabsContent value="billing" className="pt-6">
          <BillingTab />
        </TabsContent>

        {hasApiAccess && (
          <TabsContent value="api" className="pt-6">
            <ApiAccessTab />
          </TabsContent>
        )}

        <TabsContent value="preferences" className="pt-6">
          <PreferencesTab />
        </TabsContent>
      </Tabs>
    </div>
  );
}
