"use client";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

export type SeverityLevel = "critical" | "high" | "medium" | "low" | "normal";

const SEVERITY_STYLES: Record<
  SeverityLevel,
  { badge: "critical" | "warning" | "healthy" | "outline"; dot: string; bar: string; text: string }
> = {
  critical: {
    badge: "critical",
    dot: "bg-[#EF4444] animate-pulse",
    bar: "#EF4444",
    text: "text-[#EF4444]",
  },
  high: {
    badge: "warning",
    dot: "bg-[#F97316]",
    bar: "#F97316",
    text: "text-[#F97316]",
  },
  medium: {
    badge: "warning",
    dot: "bg-[#F59E0B]",
    bar: "#F59E0B",
    text: "text-[#F59E0B]",
  },
  low: {
    badge: "outline",
    dot: "bg-[#3B82F6]",
    bar: "#3B82F6",
    text: "text-[#3B82F6]",
  },
  normal: {
    badge: "healthy",
    dot: "bg-[#10B981]",
    bar: "#10B981",
    text: "text-[#10B981]",
  },
};

export function SeverityBadge({
  level,
  score,
  className,
}: {
  level?: string | null;
  score?: number | null;
  className?: string;
}) {
  const norm = ((level ?? "normal").toLowerCase() as SeverityLevel);
  const style = SEVERITY_STYLES[norm] ?? SEVERITY_STYLES.normal;
  return (
    <Badge variant={style.badge} className={cn("inline-flex items-center gap-1.5 text-[10px] uppercase", className)}>
      <span className={cn("h-1.5 w-1.5 rounded-full", style.dot)} />
      <span>{norm}</span>
      {score != null && <span className="font-mono opacity-80">({score.toFixed(0)})</span>}
    </Badge>
  );
}

export function SeverityScoreBar({
  score,
  level,
  className,
}: {
  score: number;
  level?: string | null;
  className?: string;
}) {
  const norm = ((level ?? "normal").toLowerCase() as SeverityLevel);
  const style = SEVERITY_STYLES[norm] ?? SEVERITY_STYLES.normal;
  const pct = Math.max(0, Math.min(100, score));
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <div className="flex-1 h-1.5 bg-secondary rounded-full overflow-hidden min-w-[48px]">
        <div
          className="h-full rounded-full transition-all"
          style={{ width: `${pct}%`, backgroundColor: style.bar }}
        />
      </div>
      <span className={cn("font-mono text-[11px] font-semibold tabular-nums w-8 text-right", style.text)}>
        {score.toFixed(0)}
      </span>
    </div>
  );
}
