"use client";

import { SidebarContent } from "@/components/layout/sidebar-content";
import { cn } from "@/lib/utils";
import { useUIStore } from "@/lib/store";

export function Sidebar() {
  const collapsed = useUIStore((s) => s.sidebarCollapsed);

  return (
    <aside
      className={cn(
        "hidden h-screen shrink-0 flex-col border-r border-border bg-surface transition-[width] duration-200 lg:flex",
        collapsed ? "w-16" : "w-60"
      )}
    >
      <SidebarContent collapsed={collapsed} />
    </aside>
  );
}
