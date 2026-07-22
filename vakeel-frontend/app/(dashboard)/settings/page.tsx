import type { Metadata } from "next";
import { SettingsPageClient } from "@/components/settings/settings-page-client";

export const metadata: Metadata = {
  title: "Settings",
  description: "Manage your profile, firm, billing, API access, and preferences.",
};

export default function SettingsPage() {
  return <SettingsPageClient />;
}
