"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { signOut, useSession } from "next-auth/react";
import { Bell, ChevronRight, LogOut, Search, Settings, User } from "lucide-react";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { MobileSidebar } from "@/components/layout/mobile-sidebar";
import { cn } from "@/lib/utils";
import { useProfileStore, useUIStore } from "@/lib/store";

const PATH_LABELS: Record<string, string> = {
  research: "Research",
  history: "History",
  citations: "Citations",
  settings: "Settings",
};

function useBreadcrumbs() {
  const pathname = usePathname();
  const segments = pathname.split("/").filter(Boolean);
  const crumbs = segments.map((segment) => PATH_LABELS[segment] ?? segment);
  if (segments.length === 1 && segments[0] === "research") {
    crumbs.push("New Query");
  }
  return crumbs.length > 0 ? crumbs : ["Research"];
}

function getInitials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export function Header() {
  const crumbs = useBreadcrumbs();
  const { data: session } = useSession();
  const setCommandPaletteOpen = useUIStore((s) => s.setCommandPaletteOpen);
  const avatarDataUrl = useProfileStore((s) => s.avatarDataUrl);

  const userName = session?.user?.name ?? "";

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-border bg-background px-4 sm:px-6">
      <div className="flex min-w-0 items-center gap-2">
        <MobileSidebar />
        <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-1.5 text-sm">
          {crumbs.map((crumb, i) => (
            <span key={`${crumb}-${i}`} className="flex items-center gap-1.5">
              {i > 0 && <ChevronRight className="h-3.5 w-3.5 text-muted-foreground/50" />}
              <span
                className={cn(
                  "truncate",
                  i === crumbs.length - 1 ? "font-medium text-foreground" : "text-muted-foreground"
                )}
              >
                {crumb}
              </span>
            </span>
          ))}
        </nav>
      </div>

      <button
        type="button"
        onClick={() => setCommandPaletteOpen(true)}
        className="hidden w-full max-w-md items-center gap-2 rounded-md border border-input bg-surface px-3 py-1.5 text-sm text-muted-foreground transition-colors hover:border-muted-foreground/30 sm:flex"
      >
        <Search className="h-3.5 w-3.5" />
        <span className="flex-1 text-left">Search research, citations…</span>
        <kbd className="rounded border border-border bg-background px-1.5 py-0.5 font-mono-citation text-[10px] text-muted-foreground">
          &#8984;K
        </kbd>
      </button>

      <div className="flex shrink-0 items-center gap-2">
        <Button
          variant="ghost"
          size="icon"
          className="relative"
          aria-label="Notifications"
        >
          <Bell className="h-4 w-4" />
          <span className="absolute right-2 top-2 h-1.5 w-1.5 rounded-full bg-error" />
        </Button>

        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <button type="button" className="rounded-full focus:outline-none focus-visible:ring-1 focus-visible:ring-ring">
              <Avatar className="h-8 w-8">
                {avatarDataUrl && <AvatarImage src={avatarDataUrl} alt={userName} />}
                <AvatarFallback className="bg-primary/10 text-xs font-medium text-primary">
                  {userName ? getInitials(userName) : "?"}
                </AvatarFallback>
              </Avatar>
            </button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end" className="w-56">
            <DropdownMenuLabel className="truncate">
              {userName || "Account"}
            </DropdownMenuLabel>
            <DropdownMenuSeparator />
            <DropdownMenuItem asChild>
              <Link href="/settings">
                <User className="h-4 w-4" />
                Profile
              </Link>
            </DropdownMenuItem>
            <DropdownMenuItem asChild>
              <Link href="/settings">
                <Settings className="h-4 w-4" />
                Settings
              </Link>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem onClick={() => signOut({ callbackUrl: "/login" })}>
              <LogOut className="h-4 w-4" />
              Log out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
