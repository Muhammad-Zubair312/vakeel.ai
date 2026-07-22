import type { Metadata } from "next";
import { SignupWizard } from "@/components/auth/signup-wizard";

export const metadata: Metadata = {
  title: "Start your free trial",
  description: "Create your Vakeel.ai account and start researching immigration law in minutes.",
};

export default function SignupPage() {
  return (
    <div className="min-h-screen bg-background">
      <SignupWizard />
    </div>
  );
}
