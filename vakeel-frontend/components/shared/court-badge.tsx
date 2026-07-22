import { cn } from "@/lib/utils";

const COURT_BADGE_CLASS: Record<string, string> = {
  BIA: "border-secondary/30 bg-secondary/10 text-secondary",
  USCIS: "border-success/30 bg-success/10 text-success",
  INA: "border-muted-foreground/30 bg-muted text-muted-foreground",
};

function courtBadgeClass(court: string) {
  return COURT_BADGE_CLASS[court] ?? "border-primary/30 bg-primary/10 text-primary";
}

export interface CourtBadgeProps {
  court: string;
  className?: string;
}

export function CourtBadge({ court, className }: CourtBadgeProps) {
  return (
    <span
      className={cn(
        "rounded-full border px-2 py-0.5 text-[11px] font-medium",
        courtBadgeClass(court),
        className
      )}
    >
      {court}
    </span>
  );
}
