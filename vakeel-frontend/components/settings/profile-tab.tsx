"use client";

import * as React from "react";
import { useSession } from "next-auth/react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Camera, Loader2 } from "lucide-react";
import { toast } from "sonner";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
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
import { AvatarCropModal } from "@/components/settings/avatar-crop-modal";
import { useProfileStore } from "@/lib/store";
import { changePasswordRequest } from "@/lib/api";

const FALLBACK_TIMEZONES = [
  "UTC",
  "America/New_York",
  "America/Chicago",
  "America/Denver",
  "America/Los_Angeles",
  "America/Anchorage",
  "Pacific/Honolulu",
];

const passwordSchema = z
  .object({
    currentPassword: z.string().min(1, "Current password is required"),
    newPassword: z.string().min(8, "Password must be at least 8 characters"),
    confirmPassword: z.string().min(1, "Please confirm your new password"),
  })
  .refine((data) => data.newPassword === data.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

type PasswordFormValues = z.infer<typeof passwordSchema>;

function getInitials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();
}

export function ProfileTab() {
  const { data: session } = useSession();
  const avatarDataUrl = useProfileStore((s) => s.avatarDataUrl);
  const timezone = useProfileStore((s) => s.timezone);
  const setAvatar = useProfileStore((s) => s.setAvatar);
  const setTimezone = useProfileStore((s) => s.setTimezone);
  const ensureTimezone = useProfileStore((s) => s.ensureTimezone);

  React.useEffect(() => {
    ensureTimezone();
  }, [ensureTimezone]);

  const [pendingFile, setPendingFile] = React.useState<File | null>(null);
  const fileInputRef = React.useRef<HTMLInputElement>(null);

  const timezones = React.useMemo(() => {
    if (typeof Intl !== "undefined" && typeof Intl.supportedValuesOf === "function") {
      try {
        return Intl.supportedValuesOf("timeZone");
      } catch {
        return FALLBACK_TIMEZONES;
      }
    }
    return FALLBACK_TIMEZONES;
  }, []);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<PasswordFormValues>({
    resolver: zodResolver(passwordSchema),
    defaultValues: { currentPassword: "", newPassword: "", confirmPassword: "" },
  });

  async function onSubmitPassword(values: PasswordFormValues) {
    try {
      await changePasswordRequest(values.currentPassword, values.newPassword);
      toast.success("Password updated");
      reset();
    } catch {
      toast.error("Couldn't update password", {
        description: "Please check your current password and try again.",
      });
    }
  }

  const userName = session?.user?.name ?? "";
  const userEmail = session?.user?.email ?? "";
  const role = session?.role;

  return (
    <div className="max-w-xl space-y-8">
      <section className="flex items-center gap-4">
        <div className="relative">
          <Avatar className="h-16 w-16">
            {avatarDataUrl && <AvatarImage src={avatarDataUrl} alt={userName} />}
            <AvatarFallback className="bg-primary/10 text-lg font-medium text-primary">
              {userName ? getInitials(userName) : "?"}
            </AvatarFallback>
          </Avatar>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="absolute -bottom-1 -right-1 flex h-6 w-6 items-center justify-center rounded-full border border-border bg-surface text-muted-foreground hover:text-foreground"
            aria-label="Change photo"
          >
            <Camera className="h-3 w-3" />
          </button>
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={(event) => {
              const selected = event.target.files?.[0];
              if (selected) setPendingFile(selected);
              event.target.value = "";
            }}
          />
        </div>
        <div>
          <p className="text-sm font-semibold text-foreground">{userName || "—"}</p>
          {role && (
            <Badge variant="secondary" className="mt-1 capitalize">
              {role}
            </Badge>
          )}
        </div>
      </section>

      <AvatarCropModal
        file={pendingFile}
        onClose={() => setPendingFile(null)}
        onSave={(dataUrl) => {
          setAvatar(dataUrl);
          setPendingFile(null);
          toast.success("Profile photo updated");
        }}
      />

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label>Name</Label>
          <Input value={userName} disabled />
        </div>
        <div className="space-y-1.5">
          <Label>Email</Label>
          <Input value={userEmail} disabled />
        </div>
      </section>

      <section className="space-y-1.5">
        <Label>Timezone</Label>
        <Select value={timezone} onValueChange={setTimezone}>
          <SelectTrigger className="max-w-xs">
            <SelectValue placeholder="Select timezone" />
          </SelectTrigger>
          <SelectContent className="max-h-64">
            {timezones.map((tz) => (
              <SelectItem key={tz} value={tz}>
                {tz.replace(/_/g, " ")}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </section>

      <section className="space-y-4 border-t border-border pt-6">
        <h3 className="text-sm font-semibold text-foreground">Change password</h3>
        <form onSubmit={handleSubmit(onSubmitPassword)} noValidate className="space-y-4">
          <div className="space-y-1.5">
            <Label htmlFor="currentPassword">Current password</Label>
            <Input id="currentPassword" type="password" {...register("currentPassword")} />
            {errors.currentPassword && (
              <p className="text-xs text-error">{errors.currentPassword.message}</p>
            )}
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="space-y-1.5">
              <Label htmlFor="newPassword">New password</Label>
              <Input id="newPassword" type="password" {...register("newPassword")} />
              {errors.newPassword && (
                <p className="text-xs text-error">{errors.newPassword.message}</p>
              )}
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="confirmPassword">Confirm new password</Label>
              <Input id="confirmPassword" type="password" {...register("confirmPassword")} />
              {errors.confirmPassword && (
                <p className="text-xs text-error">{errors.confirmPassword.message}</p>
              )}
            </div>
          </div>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" />}
            Update password
          </Button>
        </form>
      </section>
    </div>
  );
}
