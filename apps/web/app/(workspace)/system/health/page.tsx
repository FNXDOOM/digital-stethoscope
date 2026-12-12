"use client";
import { useSystemHealth, useMqttHealth, useAcousticMemoryStatus } from "@/lib/hooks";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import {
  Activity, CheckCircle, XCircle, AlertTriangle, HelpCircle,
  RefreshCw, ExternalLink,
} from "lucide-react";

type SvcStatus = "healthy" | "available" | "degraded" | "unreachable" | "unverified" | "unknown" | string;

function statusIcon(s: SvcStatus) {
  if (s === "healthy" || s === "available") return <CheckCircle className="h-4 w-4 text-[#10B981]" />;
  if (s === "degraded" || s === "unverified") return <AlertTriangle className="h-4 w-4 text-[#F59E0B]" />;
  if (s === "unreachable") return <XCircle className="h-4 w-4 text-[#EF4444]" />;
  return <HelpCircle className="h-4 w-4 text-[#64748B]" />;
}
function statusVariant(s: SvcStatus) {
  if (s === "healthy" || s === "available") return "healthy" as const;
  if (s === "degraded" || s === "unverified") return "warning" as const;
  if (s === "unreachable") return "critical" as const;
  return "outline" as const;
}

export default function SystemHealthPage() {
  const { data: health, isLoading, isError, refetch } = useSystemHealth();
  const { data: mqtt } = useMqttHealth();
  const { data: qdrant } = useAcousticMemoryStatus();

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError || !health) return (
    <ErrorState
      title="Backend unreachable"
      description="Cannot connect to the backend service. Ensure the API is running on port 8000."
      onRetry={() => refetch()}
    />
  );

  const services = Object.entries(health.services).map(([name, status]) => ({
    name: name.replace(/_/g, " ").replace(/\b\w/g, l => l.toUpperCase()),
    status: status as string,
    details: "",
  }));

  const uptimeMin = Math.round(health.uptime_seconds / 60);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Activity className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">System Observability</h1>
            <Badge variant={health.status === "healthy" ? "healthy" : "warning"}>
              {health.status}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            Version {health.version} · Uptime {uptimeMin}m · {health.environment}
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          <RefreshCw className="h-3.5 w-3.5 mr-1" /> Refresh
        </Button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {services.map((s) => (
          <Card key={s.name} className="bg-card border-border">
            <CardContent className="p-4 flex items-start gap-3">
              <div className="mt-0.5 shrink-0">{statusIcon(s.status)}</div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <p className="text-sm font-medium text-foreground">{s.name}</p>
                  <Badge variant={statusVariant(s.status)}>{s.status}</Badge>
                </div>
                {s.details && (
                  <p className="text-xs text-muted-foreground mt-1">{s.details}</p>
                )}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* MQTT detail */}
      {mqtt && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">MQTT Ingestion Detail (live)</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
            {[
              ["Connected", mqtt.mqtt?.connected ? "Yes" : "No"],
              ["Broker", mqtt.mqtt?.broker ?? "—"],
              ["Received", mqtt.received ?? 0],
              ["Processed", mqtt.processed ?? 0],
              ["Queue depth", mqtt.queue_depth ?? 0],
              ["Duplicates", mqtt.mqtt?.duplicates ?? 0],
              ["Invalid", mqtt.mqtt?.invalid ?? 0],
              ["Reconnects", mqtt.mqtt?.reconnects ?? 0],
            ].map(([k, v]) => (
              <div key={String(k)}>
                <span className="text-muted-foreground">{k}:</span>{" "}
                <span className="font-mono">{String(v)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Qdrant detail */}
      {qdrant && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Acoustic Memory (Qdrant)</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
            {[
              ["Collection", qdrant.collection],
              ["Vectors", qdrant.points_count],
              ["Dimension", qdrant.vector_dim],
              ["Distance", qdrant.distance],
            ].map(([k, v]) => (
              <div key={String(k)}>
                <span className="text-muted-foreground">{k}:</span>{" "}
                <span className="font-mono">{String(v ?? "—")}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="rounded-lg border border-border bg-card/50 px-4 py-3 text-xs text-muted-foreground">
        Prometheus metrics at{" "}
        <a
          href="http://localhost:8000/metrics"
          target="_blank"
          rel="noreferrer"
          className="text-[#22D3EE] inline-flex items-center gap-1 hover:underline"
        >
          /metrics <ExternalLink className="h-3 w-3" />
        </a>
        {" "}· Grafana at <a href="http://localhost:3001" target="_blank" rel="noreferrer"
          className="text-[#22D3EE] inline-flex items-center gap-1 hover:underline">
          :3001 <ExternalLink className="h-3 w-3" />
        </a>
      </div>
    </div>
  );
}
