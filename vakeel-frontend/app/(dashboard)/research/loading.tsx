import { Skeleton } from "@/components/ui/skeleton";

export default function ResearchLoading() {
  return (
    <div className="flex h-full min-h-0 flex-col gap-6">
      <Skeleton className="h-14 w-full shrink-0" />
      <div className="mx-auto w-full max-w-3xl space-y-4">
        <Skeleton className="h-32 w-full" />
        <Skeleton className="h-24 w-full" />
        <Skeleton className="h-24 w-full" />
      </div>
    </div>
  );
}
