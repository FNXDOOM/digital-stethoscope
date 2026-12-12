"use client";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { Users, ExternalLink, Shield, RefreshCw, Building2 } from "lucide-react";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export default function UsersPage() {
  const { data: info, isLoading } = useQuery({
    queryKey: ["system", "info"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/system/info`);
      if (!r.ok) return null;
      return r.json();
    },
    staleTime: 5 * 60_000,
  });

  const { data: metrics } = useQuery({
    queryKey: ["system", "metrics"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/system/metrics`);
      if (!r.ok) return null;
      return r.json();
    },
    staleTime: 60_000,
  });

  const { data: health, refetch } = useQuery({
    queryKey: ["system", "health"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/system/health`);
      if (!r.ok) return null;
      return r.json();
    },
    staleTime: 30_000,
  });

  return (
    <div className="space-y-5 max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Users className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">User Management</h1>
          </div>
          <p className="text-xs text-muted-foreground">
            Identity & access managed by Supabase Auth
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          <RefreshCw className="h-3.5 w-3.5" />
        </Button>
      </div>

      {/* Auth & access management */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
            <Shield className="h-3.5 w-3.5" /> Authentication & Access Control
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {[
              { label: "Provider", value: "Supabase Auth", badge: "active" },
              { label: "JWT enforcement", value: "API-layer, all protected routes", badge: "active" },
              { label: "Row-Level Security", value: "Recommended — not yet enabled", badge: "pending" },
            ].map(({ label, value, badge }) => (
              <div key={label} className="rounded border border-border p-3 text-xs">
                <p className="text-muted-foreground mb-1">{label}</p>
                <p className="font-medium">{value}</p>
                <Badge variant={badge === "active" ? "healthy" : "warning"} className="mt-1.5 text-[10px]">
                  {badge}
                </Badge>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap gap-3 pt-1">
            <Button
              variant="cyan"
              size="sm"
              onClick={() => window.open("https://app.supabase.com", "_blank")}
            >
              <ExternalLink className="h-3.5 w-3.5 mr-1" />
              Open Supabase Dashboard
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => window.open("https://app.supabase.com/project/_/auth/users", "_blank")}
            >
              <Users className="h-3.5 w-3.5 mr-1" />
              Manage Users (Auth tab)
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* System info */}
      {isLoading ? <LoadingSkeleton rows={3} /> : info && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
              <Building2 className="h-3.5 w-3.5" /> System Information
            </CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-3">
            {Object.entries(info as Record<string, unknown>)
              .filter(([k]) => !["environment", "features"].includes(k))
              .map(([k, v]) => (
                <div key={k}>
                  <span className="text-muted-foreground capitalize">{k.replace(/_/g, " ")}: </span>
                  <span className="font-mono">{String(v ?? "—")}</span>
                </div>
              ))}
            {health && (
              <>
                <div>
                  <span className="text-muted-foreground">API status: </span>
                  <span className="font-mono text-[#10B981]">{health.status}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Uptime: </span>
                  <span className="font-mono">{Math.round(health.uptime_seconds / 60)} min</span>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      )}

      {/* Role model description */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Role Model (database)</CardTitle>
        </CardHeader>
        <CardContent>
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border">
                {["Role", "Permissions", "Assigned via"].map(h => (
                  <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {[
                ["admin", "Full access — all routes including system/users, DELETE, schema changes", "organization_members.role"],
                ["operator", "Read + write recordings, incidents, devices. No system admin.", "organization_members.role"],
                ["researcher", "Read-only access to research data, models, datasets.", "organization_members.role"],
                ["viewer", "Read-only access to overview, incidents (view only).", "organization_members.role"],
              ].map(([role, perm, via]) => (
                <tr key={role} className="hover:bg-secondary/30">
                  <td className="py-2 font-mono font-semibold text-[#22D3EE]">{role}</td>
                  <td className="py-2 text-muted-foreground">{perm}</td>
                  <td className="py-2 font-mono text-[11px] text-muted-foreground">{via}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="text-[10px] text-muted-foreground mt-3">
            Role assignment is enforced at the API layer. Supabase RLS policies are
            recommended before multi-tenant production use — see <span className="font-mono">RLS_POLICY_REPORT.md</span>.
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
