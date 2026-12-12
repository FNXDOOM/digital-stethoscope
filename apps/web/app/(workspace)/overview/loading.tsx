import { MetricCardSkeleton } from "@/components/feedback/loading-skeleton";

export default function OverviewLoading() {
  return (
    <div className="space-y-6">
      <div className="h-8 w-64 animate-pulse rounded bg-secondary" />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-7">
        {Array.from({ length: 7 }).map((_, i) => <MetricCardSkeleton key={i} />)}
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2 h-80 animate-pulse rounded-lg bg-secondary" />
        <div className="h-80 animate-pulse rounded-lg bg-secondary" />
      </div>
    </div>
  );
}
