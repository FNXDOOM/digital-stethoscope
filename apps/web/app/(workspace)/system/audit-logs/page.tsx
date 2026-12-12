"use client";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { ClipboardList, RefreshCw, AlertTriangle, CheckCircle, Info } from "lucide-react";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

interface SystemEvent {
  id: string;
  event_type: string;
  service?: string;
  severity?: string;
  message?: string;
  created_at?: string;
}

function severityIcon(s?: string) {
  if (s === "error" || s === "critical") return <AlertTriangle className="h-3.5 w-3.5 text-[#EF4444]" />;
  if (s === "warning") return <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B]" />;
  if (s === "info") return <Info className="h-3.5 w-3.5 text-[#22D3EE]" />;
  return <CheckCircle className="h-3.5 w-3.5 text-[#10B981]" />;
}

function severityVariant(s?: string): "critical" | "warning" | "healthy" | "outline" {
  if (s === "error" || s === "critical") return "critical";
  if (s === "warning") return "warning";
  if (s === "info") return "outline";
  return "healthy";
}

const LIMIT_OPTIONS = [25, 50, 100, 200];

export default function AuditLogsPage() {
  const [limit, setLimit] = useState(50);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["system", "events", limit],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/system/events?limit=${limit}`);
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json();
    },
    refetchInterval: 20_000,
  });

  const items = (data?.items ?? []) as SystemEvent[];

  // Group by event_type for summary
  const byType: Record<string, number> = {};
  const bySeverity: Record<string, number> = {};
  for (const e of items) {
    byType[e.event_type] = (byType[e.event_type] ?? 0) + 1;
    if (e.severity) bySeverity[e.severity] = (bySeverity[e.severity] ?? 0) + 1;
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <ClipboardList className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">System Event Log</h1>
          </div>
          <p className="text-xs text-muted-foreground">
            Live system_events table · {items.length} events shown · Refreshes every 20 s
          </p>
        </div>
        <div className="flex items-center gap-2">
          <select
            value={limit}
            onChange={(e) => setLimit(Number(e.target.value))}
            className="text-xs bg-secondary border border-border rounded px-2 py-1 h-7"
          >
            {LIMIT_OPTIONS.map((n) => (
              <option key={n} value={n}>Last {n}</option>
            ))}
          </select>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Summary cards */}
      {items.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {Object.entries(bySeverity)
            .sort(([, a], [, b]) => b - a)
            .map(([sev, cnt]) => (
              <Card key={sev} className="bg-card border-border">
                <CardContent className="p-3 flex items-center gap-3">
                  <div className="mt-0.5">{severityIcon(sev)}</div>
                  <div>
                    <p className="text-xs text-muted-foreground capitalize">{sev}</p>
                    <p className="text-xl font-mono font-semibold">{cnt}</p>
                  </div>
                </CardContent>
              </Card>
            ))}
        </div>
      )}

      {/* Top event types */}
      {Object.keys(byType).length > 0 && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Event Type Breakdown</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap gap-2">
              {Object.entries(byType)
                .sort(([, a], [, b]) => b - a)
                .map(([type, cnt]) => (
                  <div key={type} className="flex items-center gap-1.5 bg-secondary rounded px-2.5 py-1 text-xs">
                    <span className="font-mono capitalize">{type.replace(/_/g, " ")}</span>
                    <span className="text-muted-foreground">×{cnt}</span>
                  </div>
                ))}
            </div>
          </CardContent>
        </Card>
      )}

      {/* Event table */}
      {isLoading ? <LoadingSkeleton rows={6} /> :
       isError ? (
         <div className="rounded border border-[#EF4444]/30 bg-[#EF4444]/5 px-4 py-3 text-xs text-[#EF4444]">
           Cannot reach backend. Ensure the API is running on port 8000.
         </div>
       ) :
       items.length === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title="No system events recorded"
          description="System events are written as the backend processes recordings, predictions, and MQTT messages. Run MQTT replay to populate."
        />
      ) : (
        <div className="rounded-lg border border-border overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["", "Timestamp", "Event Type", "Service", "Severity", "Message"].map(h => (
                  <th key={h} className="px-3 py-2.5 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.map((e) => (
                <tr key={e.id} className="bg-card hover:bg-secondary/50">
                  <td className="px-3 py-2.5 text-center">{severityIcon(e.severity)}</td>
                  <td className="px-3 py-2.5 font-mono text-[11px] text-muted-foreground whitespace-nowrap">
                    {e.created_at ? new Date(e.created_at).toLocaleString() : "—"}
                  </td>
                  <td className="px-3 py-2.5 font-mono capitalize max-w-[180px] truncate">
                    {e.event_type.replace(/_/g, " ")}
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground capitalize">
                    {e.service ?? "—"}
                  </td>
                  <td className="px-3 py-2.5">
                    {e.severity && (
                      <Badge variant={severityVariant(e.severity)} className="text-[10px]">
                        {e.severity}
                      </Badge>
                    )}
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground max-w-xs truncate">
                    {e.message ?? "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="rounded border border-border bg-secondary/40 px-4 py-2.5 text-xs text-muted-foreground">
        <span className="font-medium">Note:</span> This shows <span className="font-mono">system_events</span> (operational
        log). The <span className="font-mono">audit_logs</span> table (user action trail) is populated via Supabase Auth
        events and does not yet have a frontend API endpoint. Manage via Supabase Dashboard.
      </div>
    </div>
  );
}
