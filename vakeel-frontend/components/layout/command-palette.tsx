"use client";

import { useRouter } from "next/navigation";
import { signOut } from "next-auth/react";
import { Bookmark, Clock, LogOut, Search, Settings } from "lucide-react";
import {
  CommandDialog,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
  CommandSeparator,
} from "@/components/ui/command";
import { DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { useResearchStore, useUIStore } from "@/lib/store";

const NAV_ITEMS = [
  { label: "Research", href: "/research", icon: Search },
  { label: "History", href: "/history", icon: Clock },
  { label: "Citations", href: "/citations", icon: Bookmark },
  { label: "Settings", href: "/settings", icon: Settings },
];

export function CommandPalette() {
  const router = useRouter();
  const open = useUIStore((s) => s.commandPaletteOpen);
  const setOpen = useUIStore((s) => s.setCommandPaletteOpen);
  const history = useResearchStore((s) => s.history);

  function runCommand(action: () => void) {
    setOpen(false);
    action();
  }

  return (
    <CommandDialog open={open} onOpenChange={setOpen}>
      <DialogTitle className="sr-only">Command menu</DialogTitle>
      <DialogDescription className="sr-only">
        Search recent research, citations, and navigate the app
      </DialogDescription>
      <CommandInput placeholder="Search research, citations, or jump to a page…" />
      <CommandList>
        <CommandEmpty>No results found.</CommandEmpty>

        {history.length > 0 && (
          <>
            <CommandGroup heading="Recent queries">
              {history.slice(0, 5).map((query) => (
                <CommandItem
                  key={query.id}
                  value={`query-${query.id}-${query.query}`}
                  onSelect={() => runCommand(() => router.push(`/research?q=${query.id}`))}
                >
                  <Clock className="h-4 w-4" />
                  <span className="truncate">{query.query}</span>
                </CommandItem>
              ))}
            </CommandGroup>
            <CommandSeparator />
          </>
        )}

        <CommandGroup heading="Navigation">
          {NAV_ITEMS.map((item) => (
            <CommandItem
              key={item.href}
              value={item.label}
              onSelect={() => runCommand(() => router.push(item.href))}
            >
              <item.icon className="h-4 w-4" />
              {item.label}
            </CommandItem>
          ))}
        </CommandGroup>

        <CommandSeparator />

        <CommandGroup heading="Account">
          <CommandItem
            value="log out"
            onSelect={() => runCommand(() => signOut({ callbackUrl: "/login" }))}
          >
            <LogOut className="h-4 w-4" />
            Log out
          </CommandItem>
        </CommandGroup>
      </CommandList>
    </CommandDialog>
  );
}
