import type { Metadata } from "next";
import { HistoryPageClient } from "@/components/history/history-page-client";

export const metadata: Metadata = {
  title: "History",
  description: "Browse, search, and export your firm's past research queries.",
};

export default function HistoryPage() {
  return <HistoryPageClient />;
}
