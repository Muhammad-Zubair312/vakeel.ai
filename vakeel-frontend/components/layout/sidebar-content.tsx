"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useSession } from "next-auth/react";
import {
  Bookmark,
  ChevronsLeft,
  Clock,
  Scale,
  Search,
  Settings,
  Sparkles,
} from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { useProfileStore, useUIStore } from "@/lib/store";

const NAV_ITEMS = [
  { label: "Research", href: "/research", icon: Search },
  { label: "History", href: "/history", icon: Clock },
  { label: "Citations", href: "/citations", icon: Bookmark },
  { label: "Settings", href: "/settings", icon: Settings },
];

const QUERY_LIMIT_BY_TIER: Record<string, number | null> = {
  solo: 500,
  firm: null,
  enterprise: null,
};

function getInitials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export interface SidebarContentProps {
  collapsed: boolean;
  onNavigate?: () => void;
  showCollapseToggle?: boolean;
}

export function SidebarContent({
  collapsed,
  onNavigate,
  showCollapseToggle = true,
}: SidebarContentProps) {
  const pathname = usePathname();
  const { data: session } = useSession();
  const avatarDataUrl = useProfileStore((s) => s.avatarDataUrl);
  const toggleSidebar = useUIStore((s) => s.toggleSidebar);

  const tier = session?.subscription_tier;
  const isSolo = tier === "solo";
  const queryLimit = tier ? QUERY_LIMIT_BY_TIER[tier] : null;
  const queriesUsed = 247;

  const userName = session?.user?.name ?? "";
  const userRole = session?.role;

  return (
    <TooltipProvider delayDuration={200}>
      <div
        className={cn(
          "flex h-16 items-center gap-2 border-b border-border px-4",
          collapsed && "justify-center px-0"
        )}
      >
        <Scale className="h-5 w-5 shrink-0 text-primary" />
        {!collapsed && (
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-foreground">
              Vakeel<span className="text-primary">.ai</span>
            </p>
            {session?.firm_name && (
              <p className="truncate text-[11px] text-muted-foreground">{session.firm_name}</p>
            )}
          </div>
        )}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-2 py-4">
        {NAV_ITEMS.map((item) => {
          const isActive = pathname.startsWith(item.href);
          const link = (
            <Link
              key={item.href}
              href={item.href}
              onClick={onNavigate}
              className={cn(
                "flex items-center gap-3 rounded-md border-l-2 border-transparent px-3 py-2 text-sm font-medium text-muted-foreground transition-colors hover:bg-surface-hover hover:text-foreground",
                collapsed && "justify-center px-0",
                isActive &&
                  "border-primary bg-primary/10 text-primary hover:bg-primary/10 hover:text-primary"
              )}
            >
              <item.icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </Link>
          );

          if (!collapsed) return link;

          return (
            <Tooltip key={item.href}>
              <TooltipTrigger asChild>{link}</TooltipTrigger>
              <TooltipContent side="right">{item.label}</TooltipContent>
            </Tooltip>
          );
        })}
      </nav>

      {!collapsed && isSolo && queryLimit && (
        <div className="border-t border-border px-4 py-4">
          <div className="flex items-center justify-between text-xs text-muted-foreground">
            <span>
              {queriesUsed} / {queryLimit} queries
            </span>
            <span>{Math.round((queriesUsed / queryLimit) * 100)}%</span>
          </div>
          <Progress value={(queriesUsed / queryLimit) * 100} className="mt-2 h-1.5" />
          <p className="mt-1 text-[11px] text-muted-foreground">this month</p>
        </div>
      )}

      <div className="border-t border-border p-3">
        {!collapsed && isSolo && (
          <Button size="sm" className="mb-3 w-full">
            <Sparkles className="h-3.5 w-3.5" />
            Upgrade
          </Button>
        )}

        <div className={cn("flex items-center gap-2", collapsed && "justify-center")}>
          <Avatar className="h-8 w-8">
            {avatarDataUrl && <AvatarImage src={avatarDataUrl} alt={userName} />}
            <AvatarFallback className="bg-primary/10 text-xs font-medium text-primary">
              {userName ? getInitials(userName) : "?"}
            </AvatarFallback>
          </Avatar>
          {!collapsed && (
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-foreground">
                {userName || "Loading…"}
              </p>
              {userRole && (
                <p className="truncate text-[11px] capitalize text-muted-foreground">{userRole}</p>
              )}
            </div>
          )}
        </div>

        {showCollapseToggle && (
          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                className={cn("mt-2 h-7 w-7 text-muted-foreground", collapsed && "mx-auto rotate-180")}
                onClick={toggleSidebar}
                aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              >
                <ChevronsLeft className="h-4 w-4" />
              </Button>
            </TooltipTrigger>
            <TooltipContent side="right">
              {collapsed ? "Expand" : "Collapse"} (&#8984;B)
            </TooltipContent>
          </Tooltip>
        )}
      </div>
    </TooltipProvider>
  );
}
