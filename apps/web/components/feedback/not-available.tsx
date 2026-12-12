import { Construction } from "lucide-react";
import { cn } from "@/lib/utils";

interface NotAvailableProps {
  title?: string;
  description?: string;
  reason?: string;
  className?: string;
}

export function NotAvailable({
  title = "Not available in this release",
  description,
  reason,
  className,
}: NotAvailableProps) {
  return (
    <div className={cn("flex flex-col items-center justify-center gap-4 py-20 text-center", className)}>
      <div className="rounded-full border border-[#64748B]/30 bg-[#64748B]/10 p-5">
        <Construction className="h-7 w-7 text-[#64748B]" />
      </div>
      <div className="max-w-sm space-y-1">
        <p className="text-sm font-medium text-foreground">{title}</p>
        {description && <p className="text-xs text-muted-foreground">{description}</p>}
        {reason && (
          <p className="text-xs text-muted-foreground border border-border rounded px-3 py-1.5 mt-2">
            {reason}
          </p>
        )}
      </div>
    </div>
  );
}
