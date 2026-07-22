"use client";

import * as React from "react";
import { useUIStore } from "@/lib/store";

// Registers the app's global keyboard shortcuts in one place. Cmd+Enter to
// submit a query is intentionally NOT here — it's contextual to the research
// textarea and stays local to QueryInput, where focus already scopes it.
export function useKeyboard() {
  const commandPaletteOpen = useUIStore((s) => s.commandPaletteOpen);
  const setCommandPaletteOpen = useUIStore((s) => s.setCommandPaletteOpen);
  const toggleSidebar = useUIStore((s) => s.toggleSidebar);
  const toggleHistoryPanel = useUIStore((s) => s.toggleHistoryPanel);

  React.useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (!event.metaKey && !event.ctrlKey) return;

      switch (event.key.toLowerCase()) {
        case "k":
          event.preventDefault();
          setCommandPaletteOpen(!commandPaletteOpen);
          break;
        case "b":
          event.preventDefault();
          toggleSidebar();
          break;
        case "h":
          event.preventDefault();
          toggleHistoryPanel();
          break;
        default:
          break;
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [commandPaletteOpen, setCommandPaletteOpen, toggleSidebar, toggleHistoryPanel]);
}
