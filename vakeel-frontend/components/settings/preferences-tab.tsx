"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { Switch } from "@/components/ui/switch";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { usePreferencesStore } from "@/lib/store";
import { QUERY_TYPES } from "@/lib/types";

const CIRCUIT_SCOPES = [
  "All Circuits",
  "1st Circuit",
  "2nd Circuit",
  "3rd Circuit",
  "4th Circuit",
  "5th Circuit",
  "6th Circuit",
  "7th Circuit",
  "8th Circuit",
  "9th Circuit",
  "10th Circuit",
  "11th Circuit",
  "D.C. Circuit",
  "Federal Circuit",
];

const SHORTCUTS: { keys: string; description: string }[] = [
  { keys: "⌘K", description: "Open command palette" },
  { keys: "⌘B", description: "Toggle sidebar" },
  { keys: "⌘H", description: "Toggle research history panel" },
  { keys: "⌘⏎", description: "Submit a research query" },
  { keys: "Esc", description: "Close command palette or dialog" },
];

export function PreferencesTab() {
  const defaultVisaCategory = usePreferencesStore((s) => s.defaultVisaCategory);
  const defaultCircuitScope = usePreferencesStore((s) => s.defaultCircuitScope);
  const streamingMode = usePreferencesStore((s) => s.streamingMode);
  const weeklyDigest = usePreferencesStore((s) => s.weeklyDigest);
  const setDefaultVisaCategory = usePreferencesStore((s) => s.setDefaultVisaCategory);
  const setDefaultCircuitScope = usePreferencesStore((s) => s.setDefaultCircuitScope);
  const setStreamingMode = usePreferencesStore((s) => s.setStreamingMode);
  const setWeeklyDigest = usePreferencesStore((s) => s.setWeeklyDigest);

  return (
    <div className="max-w-2xl space-y-8">
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label>Default visa category filter</Label>
          <Select value={defaultVisaCategory} onValueChange={(v) => setDefaultVisaCategory(v as typeof defaultVisaCategory)}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {QUERY_TYPES.map((type) => (
                <SelectItem key={type} value={type}>
                  {type}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>

        <div className="space-y-1.5">
          <Label>Default circuit scope</Label>
          <Select value={defaultCircuitScope} onValueChange={setDefaultCircuitScope}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent className="max-h-64">
              {CIRCUIT_SCOPES.map((circuit) => (
                <SelectItem key={circuit} value={circuit}>
                  {circuit}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </section>

      <section className="space-y-4 border-t border-border pt-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-foreground">Stream answers token-by-token</p>
            <p className="text-xs text-muted-foreground">
              Turn off to wait and show the full answer at once.
            </p>
          </div>
          <Switch checked={streamingMode} onCheckedChange={setStreamingMode} />
        </div>

        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm font-medium text-foreground">Weekly digest email</p>
            <p className="text-xs text-muted-foreground">
              A weekly summary of your firm&rsquo;s research activity.
            </p>
          </div>
          <Switch checked={weeklyDigest} onCheckedChange={setWeeklyDigest} />
        </div>
      </section>

      <section className="space-y-3 border-t border-border pt-6">
        <h3 className="text-sm font-semibold text-foreground">Keyboard shortcuts</h3>
        <div className="rounded-lg border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-32">Shortcut</TableHead>
                <TableHead>Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {SHORTCUTS.map((shortcut) => (
                <TableRow key={shortcut.keys}>
                  <TableCell>
                    <kbd className="rounded border border-border bg-background px-1.5 py-0.5 font-mono-citation text-xs text-foreground">
                      {shortcut.keys}
                    </kbd>
                  </TableCell>
                  <TableCell className="text-muted-foreground">{shortcut.description}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </section>
    </div>
  );
}
