"use client";

import * as React from "react";
import { useSession } from "next-auth/react";
import { Mail, Trash2, X } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { useFirmStore } from "@/lib/store";
import type { UserRole } from "@/lib/types";

const ROLE_OPTIONS: UserRole[] = ["attorney", "paralegal", "admin"];

export function FirmTab() {
  const { data: session } = useSession();
  const members = useFirmStore((s) => s.members);
  const pendingInvites = useFirmStore((s) => s.pendingInvites);
  const seedSelf = useFirmStore((s) => s.seedSelf);
  const inviteMember = useFirmStore((s) => s.inviteMember);
  const cancelInvite = useFirmStore((s) => s.cancelInvite);
  const removeMember = useFirmStore((s) => s.removeMember);
  const changeMemberRole = useFirmStore((s) => s.changeMemberRole);

  const [firmName, setFirmName] = React.useState(session?.firm_name ?? "");
  const [inviteEmail, setInviteEmail] = React.useState("");
  const [inviteRole, setInviteRole] = React.useState<UserRole>("attorney");

  React.useEffect(() => {
    if (session?.firm_name) setFirmName(session.firm_name);
  }, [session?.firm_name]);

  React.useEffect(() => {
    if (session?.user?.id && session.user.name && session.user.email && session.role) {
      seedSelf({
        id: session.user.id,
        name: session.user.name,
        email: session.user.email,
        role: session.role,
        status: "active",
      });
    }
  }, [session, seedSelf]);

  function handleSendInvite() {
    if (!inviteEmail.trim()) return;
    inviteMember(inviteEmail.trim(), inviteRole);
    toast.success("Invite sent", { description: inviteEmail.trim() });
    setInviteEmail("");
  }

  const selfId = session?.user?.id;

  return (
    <div className="max-w-3xl space-y-8">
      <section className="space-y-1.5">
        <Label htmlFor="firmName">Firm name</Label>
        <div className="flex max-w-sm gap-2">
          <Input id="firmName" value={firmName} onChange={(e) => setFirmName(e.target.value)} />
          <Button
            variant="outline"
            onClick={() => toast.success("Firm name saved")}
          >
            Save
          </Button>
        </div>
      </section>

      <section className="space-y-3">
        <h3 className="text-sm font-semibold text-foreground">Team members</h3>
        <div className="rounded-lg border border-border bg-surface">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Name</TableHead>
                <TableHead>Email</TableHead>
                <TableHead className="w-40">Role</TableHead>
                <TableHead className="w-24">Status</TableHead>
                <TableHead className="w-20 text-right">Actions</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {members.map((member) => (
                <TableRow key={member.id}>
                  <TableCell className="text-foreground">{member.name}</TableCell>
                  <TableCell className="text-muted-foreground">{member.email}</TableCell>
                  <TableCell>
                    <Select
                      value={member.role}
                      onValueChange={(value) => changeMemberRole(member.id, value as UserRole)}
                      disabled={member.id === selfId}
                    >
                      <SelectTrigger className="h-8 w-32 text-xs">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        {ROLE_OPTIONS.map((role) => (
                          <SelectItem key={role} value={role} className="capitalize">
                            {role}
                          </SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  </TableCell>
                  <TableCell>
                    <Badge variant="secondary" className="text-[11px]">
                      Active
                    </Badge>
                  </TableCell>
                  <TableCell className="text-right">
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-error hover:text-error"
                      disabled={member.id === selfId}
                      onClick={() => removeMember(member.id)}
                      aria-label={`Remove ${member.name}`}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </section>

      <section className="space-y-3">
        <h3 className="text-sm font-semibold text-foreground">Invite a team member</h3>
        <div className="flex flex-wrap items-end gap-2">
          <div className="min-w-[220px] flex-1 space-y-1.5">
            <Label htmlFor="inviteEmail">Email</Label>
            <Input
              id="inviteEmail"
              type="email"
              placeholder="colleague@firm.com"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
            />
          </div>
          <div className="space-y-1.5">
            <Label>Role</Label>
            <Select value={inviteRole} onValueChange={(v) => setInviteRole(v as UserRole)}>
              <SelectTrigger className="w-36">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {ROLE_OPTIONS.map((role) => (
                  <SelectItem key={role} value={role} className="capitalize">
                    {role}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
          <Button onClick={handleSendInvite} disabled={!inviteEmail.trim()}>
            <Mail className="h-3.5 w-3.5" />
            Send Invite
          </Button>
        </div>

        {pendingInvites.length > 0 && (
          <div className="space-y-2 pt-2">
            <p className="text-xs font-medium text-muted-foreground">Pending invites</p>
            {pendingInvites.map((invite) => (
              <div
                key={invite.email}
                className="flex items-center justify-between rounded-md border border-border bg-surface px-3 py-2 text-sm"
              >
                <div>
                  <span className="text-foreground">{invite.email}</span>
                  <span className="ml-2 text-xs capitalize text-muted-foreground">{invite.role}</span>
                </div>
                <button
                  type="button"
                  onClick={() => cancelInvite(invite.email)}
                  aria-label={`Cancel invite to ${invite.email}`}
                  className="text-muted-foreground transition-colors hover:text-error"
                >
                  <X className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
