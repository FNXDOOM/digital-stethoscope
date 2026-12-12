import { cn } from "@/lib/utils";
import type { LucideIcon } from "lucide-react";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { Info } from "lucide-react";

interface MetricCardProps {
  title: string;
  value: string | number;
  unit?: string;
  subtitle?: string;
  trend?: { value: number; label: string };
  status?: "healthy" | "warning" | "critical" | "info" | "neutral";
  icon?: LucideIcon;
  tooltip?: string;
  className?: string;
}

const statusColors = {
  healthy: "text-[#10B981]",
  warning: "text-[#F59E0B]",
  critical: "text-[#EF4444]",
  info:    "text-[#3B82F6]",
  neutral: "text-foreground",
};

export function MetricCard({
  title, value, unit, subtitle, trend, status = "neutral", icon: Icon, tooltip, className,
}: MetricCardProps) {
  return (
    <div className={cn(
      "rounded-lg border border-border bg-card p-5 flex flex-col gap-2 hover:border-[#243247] transition-colors",
      className
    )}>
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted-foreground uppercase tracking-wider">{title}</span>
        <div className="flex items-center gap-1">
          {Icon && <Icon className={cn("h-4 w-4", statusColors[status])} />}
          {tooltip && (
            <TooltipProvider>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Info className="h-3 w-3 text-muted-foreground cursor-help" />
                </TooltipTrigger>
                <TooltipContent className="max-w-xs">{tooltip}</TooltipContent>
              </Tooltip>
            </TooltipProvider>
          )}
        </div>
      </div>

      <div className="flex items-baseline gap-1">
        <span className={cn("font-mono text-2xl font-semibold tabular-nums", statusColors[status])}>
          {value}
        </span>
        {unit && <span className="text-xs text-muted-foreground">{unit}</span>}
      </div>

      {(subtitle || trend) && (
        <div className="flex items-center gap-2">
          {subtitle && <span className="text-xs text-muted-foreground">{subtitle}</span>}
          {trend && (
            <span className={cn("text-xs font-medium", trend.value >= 0 ? "text-[#10B981]" : "text-[#EF4444]")}>
              {trend.value >= 0 ? "↑" : "↓"} {Math.abs(trend.value)}% {trend.label}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
