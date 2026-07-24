import { Skeleton } from "@/components/ui/skeleton";

export default function MarketingLoading() {
  return (
    <div className="mx-auto flex w-full max-w-5xl flex-col items-center gap-6 px-6 py-24">
      <Skeleton className="h-10 w-2/3" />
      <Skeleton className="h-5 w-1/2" />
      <Skeleton className="h-10 w-40" />
    </div>
  );
}
