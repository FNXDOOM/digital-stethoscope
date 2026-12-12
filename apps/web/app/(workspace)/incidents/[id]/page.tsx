"use client";
import { useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { AlertTriangle, ArrowLeft, CheckCircle, AlertCircle } from "lucide-react";
import Link from "next/link";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

const STATUS_OPTIONS = ["open","acknowledged","investigating","resolved","dismissed"];
const PRIORITY_OPTIONS = ["low","medium","high","critical"];

export default function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const qc = useQueryClient();
  const [newStatus, setNewStatus] = useState("");

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: qk.incident(id),
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/incidents/${id}`);
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json();
    },
    enabled: !!id,
  });

  const patch = useMutation({
    mutationFn: async (updates: Record<string, unknown>) => {
      const token = typeof window !== "undefined" ? localStorage.getItem("ds2_access_token") : null;
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (token) headers["Authorization"] = `Bearer ${token}`;
      const r = await fetch(`${BASE}/api/v1/incidents/${id}`, {
        method: "PATCH",
        headers,
        body: JSON.stringify(updates),
      });
      if (!r.ok) throw new Error(r.status === 401 ? "Sign in required to update incidents." : `Update failed (${r.status})`);
      return r.json();
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.incident(id) });
      qc.invalidateQueries({ queryKey: qk.incidents() });
      refetch();
    },
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError || !data) return <ErrorState title="Incident not found" description={`ID: ${id}`} />;

  const inc = data as Record<string, unknown>;

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Link href="/incidents"><Button variant="ghost" size="sm"><ArrowLeft className="h-4 w-4 mr-1" /> Back</Button></Link>
        <div>
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">{String(inc.title ?? "Incident")}</h1>
            <Badge variant={
              inc.status === "resolved" ? "healthy" :
              inc.status === "investigating" ? "warning" :
              inc.status === "open" ? "critical" : "outline"
            }>{String(inc.status)}</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            ID: <span className="font-mono">{String(inc.id)}</span> ·
            Category: {String(inc.category ?? "—").replace(/_/g, " ")} ·
            Priority: {String(inc.priority ?? "—")}
          </p>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="bg-card border-border">
          <CardHeader className="pb-2"><CardTitle className="text-xs text-muted-foreground">Details</CardTitle></CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
            {[
              ["Category", String(inc.category ?? "—").replace(/_/g, " ")],
              ["Priority", String(inc.priority ?? "—")],
              ["Status", String(inc.status ?? "—")],
              ["Assigned to", String(inc.assigned_to ?? "Unassigned")],
              ["Created", inc.created_at ? new Date(String(inc.created_at)).toLocaleString() : "—"],
              ["Updated", inc.updated_at ? new Date(String(inc.updated_at)).toLocaleString() : "—"],
              ["Resolved", inc.resolved_at ? new Date(String(inc.resolved_at)).toLocaleString() : "—"],
              ["Physically confirmed", inc.is_physically_confirmed ? "YES (documented)" : "No — requires physical evidence"],
            ].map(([k, v]) => (
              <div key={String(k)}><span className="text-muted-foreground">{k}:</span> <span className="font-mono">{String(v)}</span></div>
            ))}
          </CardContent>
        </Card>

        <Card className="bg-card border-border">
          <CardHeader className="pb-2"><CardTitle className="text-xs text-muted-foreground">Update Status</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {patch.isError && (
              <p className="text-xs text-[#EF4444]">{(patch.error as Error).message}</p>
            )}
            <Select value={newStatus || String(inc.status)} onValueChange={setNewStatus}>
              <SelectTrigger className="h-7 text-xs bg-secondary border-border">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {STATUS_OPTIONS.map(s => <SelectItem key={s} value={s} className="text-xs capitalize">{s}</SelectItem>)}
              </SelectContent>
            </Select>
            <Button
              variant="cyan" size="sm"
              disabled={patch.isPending || !newStatus || newStatus === inc.status}
              onClick={() => patch.mutate({ status: newStatus })}
            >
              {patch.isPending ? "Saving…" : "Update Status"}
            </Button>
            <div className="text-xs text-muted-foreground border-t border-border pt-2">
              <span className="text-[#F59E0B]">⚠</span> Human verification required before marking as physically confirmed leak.
            </div>
          </CardContent>
        </Card>
      </div>

      {typeof inc.description === "string" && inc.description && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2"><CardTitle className="text-xs text-muted-foreground">Description</CardTitle></CardHeader>
          <CardContent className="text-xs text-foreground">{inc.description}</CardContent>
        </Card>
      )}

      {typeof inc.resolution_notes === "string" && inc.resolution_notes && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2"><CardTitle className="text-xs text-muted-foreground">Resolution Notes</CardTitle></CardHeader>
          <CardContent className="text-xs">{inc.resolution_notes}</CardContent>
        </Card>
      )}
    </div>
  );
}
