"use client";
import { useState } from "react";
import { useIncidents } from "@/lib/hooks";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { AlertTriangle, RefreshCw, ChevronRight } from "lucide-react";
import Link from "next/link";

const CATEGORIES = ["all", "suspected_leakage", "acoustic_anomaly", "sensor_fault", "device_offline", "data_quality", "processing_failure"];
const STATUSES = ["all", "open", "acknowledged", "investigating", "resolved", "dismissed"];

function priorityVariant(p: string) {
  if (p === "critical") return "critical" as const;
  if (p === "high") return "warning" as const;
  if (p === "medium") return "outline" as const;
  return "outline" as const;
}

function statusVariant(s: string) {
  if (s === "resolved") return "healthy" as const;
  if (s === "investigating") return "warning" as const;
  if (s === "open") return "critical" as const;
  return "outline" as const;
}

export default function IncidentsPage() {
  const [statusFilter, setStatusFilter] = useState("all");
  const { data, isLoading, isError, refetch } = useIncidents({
    status: statusFilter !== "all" ? statusFilter : undefined,
    limit: 50,
  });

  const items = (data?.items ?? []) as Array<Record<string, unknown>>;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <AlertTriangle className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Incident Management</h1>
            <Badge variant="outline">{data?.total ?? 0} total</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            All incidents sourced from live database · Human verification required to confirm physical leaks
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          <RefreshCw className="h-3.5 w-3.5" />
        </Button>
      </div>

      <div className="flex gap-3 flex-wrap">
        <Select value={statusFilter} onValueChange={setStatusFilter}>
          <SelectTrigger className="w-36 h-7 text-xs bg-secondary border-border">
            <SelectValue placeholder="Status" />
          </SelectTrigger>
          <SelectContent>
            {STATUSES.map(s => (
              <SelectItem key={s} value={s} className="text-xs capitalize">{s}</SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {isLoading ? <LoadingSkeleton rows={6} /> :
       isError ? <ErrorState title="Incidents unavailable" description="Cannot load from database." onRetry={() => refetch()} /> :
       items.length === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title="No incidents"
          description={statusFilter !== "all"
            ? `No incidents with status "${statusFilter}".`
            : "No incidents found. Run dataset replay to generate acoustic events that may trigger incidents."}
        />
      ) : (
        <div className="rounded-lg border border-border overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["Title", "Category", "Status", "Priority", "Confirmed?", "Created", ""].map(h => (
                  <th key={h} className="px-4 py-2.5 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.map(inc => (
                <tr key={String(inc.id)} className="bg-card hover:bg-secondary/50 transition-colors">
                  <td className="px-4 py-3 font-medium text-foreground max-w-xs truncate">{String(inc.title ?? "—")}</td>
                  <td className="px-4 py-3 text-muted-foreground capitalize">{String(inc.category ?? "—").replace(/_/g, " ")}</td>
                  <td className="px-4 py-3">
                    <Badge variant={statusVariant(String(inc.status))}>{String(inc.status)}</Badge>
                  </td>
                  <td className="px-4 py-3">
                    <Badge variant={priorityVariant(String(inc.priority))}>{String(inc.priority)}</Badge>
                  </td>
                  <td className="px-4 py-3">
                    {inc.is_physically_confirmed
                      ? <span className="text-[#EF4444] font-semibold">Yes</span>
                      : <span className="text-muted-foreground">Unconfirmed</span>}
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">
                    {inc.created_at ? new Date(String(inc.created_at)).toLocaleDateString() : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <Link href={`/incidents/${String(inc.id)}`}>
                      <Button variant="ghost" size="icon" className="h-7 w-7">
                        <ChevronRight className="h-4 w-4" />
                      </Button>
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
