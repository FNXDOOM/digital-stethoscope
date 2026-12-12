import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

interface ErrorStateProps {
  title?: string;
  /** Alias: description */
  message?: string;
  description?: string;
  retry?: () => void;
  /** Alias: onRetry */
  onRetry?: () => void;
  className?: string;
  compact?: boolean;
}

export function ErrorState({
  title = "Something went wrong",
  message,
  description,
  retry,
  onRetry,
  className,
  compact,
}: ErrorStateProps) {
  const msg = message ?? description;
  const handler = retry ?? onRetry;
  return (
    <div className={cn(
      "flex flex-col items-center justify-center gap-4 text-center",
      compact ? "py-8" : "py-16",
      className,
    )}>
      <div className="rounded-full border border-[#EF4444]/30 bg-[#EF4444]/10 p-4">
        <AlertTriangle className="h-6 w-6 text-[#EF4444]" />
      </div>
      <div className="space-y-1">
        <p className="text-sm font-medium text-foreground">{title}</p>
        {msg && <p className="text-xs text-muted-foreground max-w-xs">{msg}</p>}
      </div>
      {handler && (
        <Button variant="outline" size="sm" onClick={handler}>Retry</Button>
      )}
    </div>
  );
}
