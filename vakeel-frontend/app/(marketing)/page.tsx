import type { Metadata } from "next";
import { Hero } from "@/components/marketing/hero";
import { ProblemSection } from "@/components/marketing/problem-section";
import { HowItWorks } from "@/components/marketing/how-it-works";
import { FeatureGrid } from "@/components/marketing/feature-grid";
import { SocialProof } from "@/components/marketing/social-proof";
import { Pricing } from "@/components/marketing/pricing";
import { CtaBanner } from "@/components/marketing/cta-banner";

export const metadata: Metadata = {
  title: "Vakeel.ai — Immigration Research That Thinks in Precedents",
  description:
    "Vakeel.ai traces BIA decisions through circuit courts to current USCIS policy — multi-hop reasoning that flat search architecturally cannot do.",
};

export default function MarketingHomePage() {
  return (
    <>
      <Hero />
      <ProblemSection />
      <HowItWorks />
      <FeatureGrid />
      <SocialProof />
      <Pricing />
      <CtaBanner />
    </>
  );
}
