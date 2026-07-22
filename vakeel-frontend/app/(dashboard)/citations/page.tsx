import type { Metadata } from "next";
import { CitationsPageClient } from "@/components/citations/citations-page-client";

export const metadata: Metadata = {
  title: "Citations",
  description: "Your saved research citations, organized with notes and tags.",
};

export default function CitationsPage() {
  return <CitationsPageClient />;
}
