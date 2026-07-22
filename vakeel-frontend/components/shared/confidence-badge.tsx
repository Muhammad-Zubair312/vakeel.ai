import { cn } from "@/lib/utils";

export interface ConfidenceBadgeProps {
  confidence: number;
  variant?: "pill" | "solid" | "inline";
  className?: string;
}

function confidenceTone(confidence: number) {
  if (confidence >= 0.8) return { text: "text-success", dot: "bg-success", solid: "border-success/30 bg-success/10 text-success" };
  if (confidence >= 0.6) return { text: "text-warning", dot: "bg-warning", solid: "border-warning/30 bg-warning/10 text-warning" };
  return { text: "text-error", dot: "bg-error", solid: "border-error/30 bg-error/10 text-error" };
}

export function ConfidenceBadge({ confidence, variant = "pill", className }: ConfidenceBadgeProps) {
  const tone = confidenceTone(confidence);
  const percent = Math.round(confidence * 100);

  if (variant === "solid") {
    return (
      <span
        className={cn(
          "inline-flex rounded-full border px-2 py-0.5 text-[11px] font-medium",
          tone.solid,
          className
        )}
      >
        {percent}%
      </span>
    );
  }

  if (variant === "inline") {
    return (
      <span className={cn("flex items-center gap-1 text-muted-foreground", className)}>
        <span className={cn("h-1.5 w-1.5 rounded-full", tone.dot)} />
        {percent}%
      </span>
    );
  }

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-2.5 py-1 text-xs font-medium",
        tone.text,
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 rounded-full", tone.dot)} />
      {percent}% confident
    </span>
  );
}
