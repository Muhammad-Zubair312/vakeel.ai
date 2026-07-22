import type { Metadata } from "next";
import { ResearchPageClient } from "@/components/research/research-page-client";

export const metadata: Metadata = {
  title: "Research",
  description: "Ask an immigration law question and get a cited, circuit-aware answer.",
};

export default function ResearchPage() {
  return <ResearchPageClient />;
}
