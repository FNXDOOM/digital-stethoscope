"use client";
import {
  useSystemHealth, useSystemMetrics, useMqttHealth, useModels,
  useIncidents, useReadings, useAlerts, useAcknowledgeAlert, usePipelines,
} from "@/lib/hooks";
import { DataSourceIndicator } from "@/components/layout/data-source-indicator";
import { SeverityBadge, SeverityScoreBar } from "@/components/severity-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import {
  Activity, AlertTriangle, RefreshCw, CheckCircle, Gauge, Network, Bell, Check,
} from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { useRouter } from "next/navigation";

function KPI({ label, value, sub, color }: { label: string; value: string | number; sub?: string; color?: string }) {
  return (
    <Card className="bg-card border-border">
      <CardContent className="p-4">
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="text-2xl font-mono font-semibold mt-1 tabular-nums" style={{ color }}>
          {value}
        </p>
        {sub && <p className="text-[10px] text-muted-foreground mt-0.5">{sub}</p>}
      </CardContent>
    </Card>
  );
}

export default function OverviewPage() {
  const router = useRouter();
  const { data: health, isLoading: healthLoad, refetch } = useSystemHealth();
  const { data: metrics, isLoading: metricsLoad } = useSystemMetrics();
  const { data: mqtt } = useMqttHealth();
  const { data: models } = useModels();
  const { data: incidents } = useIncidents({ status: "open", limit: 6 });
  const { data: readingsData } = useReadings({ limit: 8 });
  const { data: alertsData } = useAlerts({ is_acknowledged: false, limit: 6 });
  const { data: pipelinesData } = usePipelines();
  const ackAlert = useAcknowledgeAlert();

  const loading = healthLoad || metricsLoad;

  const rec = metrics?.recordings;
  const inc = metrics?.incidents;
  const primary = models?.primary_algorithm ?? "—";
  const sevSummary = readingsData?.summary;
  const recentReadings = readingsData?.items ?? [];
  const activeAlerts = (alertsData?.items ?? []) as Array<Record<string, unknown>>;
  const pipelines = (pipelinesData?.items ?? []) as Array<Record<string, unknown>>;

  const handleAck = async (id: string) => {
    try {
      await ackAlert.mutateAsync(id);
      toast.success("Alert acknowledged");
    } catch {
      toast.error("Sign in required to acknowledge alerts", {
        action: { label: "Sign in", onClick: () => router.push("/sign-in") },
      });
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Activity className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Operations Command Center</h1>
            {health && (
              <Badge variant={health.status === "healthy" ? "healthy" : "warning"}>
                {health.status}
              </Badge>
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            Live acoustic infrastructure telemetry · PostgreSQL, DSP, ML inference, Qdrant & MQTT
            {health ? ` · Uptime ${Math.round(health.uptime_seconds / 60)}m` : ""}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <DataSourceIndicator />
          <Link href="/acoustic-lab">
            <Button variant="cyan" size="sm">Analyze Audio</Button>
          </Link>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {loading ? <LoadingSkeleton rows={6} /> : (
        <>
          {/* KPI row */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <KPI
              label="Analyzed Readings"
              value={sevSummary?.total.toLocaleString() ?? rec?.processed.toLocaleString() ?? "0"}
              sub={`${rec?.total ?? 0} total records`}
              color="#22D3EE"
            />
            <KPI
              label="Critical / High Leaks"
              value={((sevSummary?.critical ?? 0) + (sevSummary?.high ?? 0)).toLocaleString()}
              sub={`${sevSummary?.leaks_detected ?? 0} total leaks`}
              color={((sevSummary?.critical ?? 0) + (sevSummary?.high ?? 0)) > 0 ? "#EF4444" : "#10B981"}
            />
            <KPI
              label="Avg Severity Score"
              value={sevSummary ? `${sevSummary.avg_severity_score.toFixed(1)}` : "0.0"}
              sub="out of 100"
              color={(sevSummary?.avg_severity_score ?? 0) >= 50 ? "#F59E0B" : "#10B981"}
            />
            <KPI
              label="Open Incidents"
              value={inc?.open.toLocaleString() ?? "0"}
              sub={`${inc?.resolved ?? 0} resolved`}
              color={(inc?.open ?? 0) > 0 ? "#F59E0B" : undefined}
            />
            <KPI
              label="MQTT Stream"
              value={mqtt?.processed?.toLocaleString() ?? "0"}
              sub={mqtt?.mqtt?.connected ? "broker connected" : "broker disconnected"}
              color={mqtt?.mqtt?.connected ? "#10B981" : "#EF4444"}
            />
            <KPI
              label="Active Model"
              value={primary}
              sub={`${models?.models?.length ?? 0} models ready`}
            />
          </div>

          {/* Service health strip */}
          {health && (
            <div className="flex flex-wrap gap-2">
              {Object.entries(health.services).map(([name, status]) => (
                <div key={name} className="flex items-center gap-1.5 text-xs bg-secondary rounded-md px-2.5 py-1.5">
                  {status === "healthy" || status === "available"
                    ? <CheckCircle className="h-3 w-3 text-[#10B981]" />
                    : <AlertTriangle className="h-3 w-3 text-[#F59E0B]" />}
                  <span className="capitalize">{name.replace(/_/g, " ")}</span>
                </div>
              ))}
            </div>
          )}

          {/* Severity Breakdown Strip */}
          {sevSummary && (
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                    <Gauge className="h-3.5 w-3.5 text-[#22D3EE]" /> Live Acoustic Severity Distribution
                  </CardTitle>
                  <Link href="/readings" className="text-[11px] text-[#22D3EE] hover:underline">
                    Open Readings Monitor →
                  </Link>
                </div>
              </CardHeader>
              <CardContent className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs">
                {[
                  { level: "critical", count: sevSummary.critical, color: "#EF4444" },
                  { level: "high", count: sevSummary.high, color: "#F97316" },
                  { level: "medium", count: sevSummary.medium, color: "#F59E0B" },
                  { level: "low", count: sevSummary.low, color: "#3B82F6" },
                  { level: "normal", count: sevSummary.normal, color: "#10B981" },
                ].map((s) => (
                  <div key={s.level} className="rounded border border-border bg-secondary/40 px-3 py-2 flex items-center justify-between">
                    <SeverityBadge level={s.level} />
                    <span className="font-mono font-semibold text-sm" style={{ color: s.color }}>
                      {s.count}
                    </span>
                  </div>
                ))}
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Live Readings & Severity */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                    <Gauge className="h-3.5 w-3.5" /> Latest Acoustic Readings
                  </CardTitle>
                  <Link href="/readings" className="text-[11px] text-[#22D3EE] hover:underline">View all</Link>
                </div>
              </CardHeader>
              <CardContent>
                {recentReadings.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-6 text-center">
                    No analyzed readings yet. Upload a recording in{" "}
                    <Link href="/acoustic-lab" className="text-[#22D3EE] underline">Acoustic Lab</Link>{" "}
                    or stream sensor telemetry from{" "}
                    <Link href="/devices" className="text-[#22D3EE] underline">Devices</Link>.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {recentReadings.slice(0, 6).map((r) => (
                      <div key={r.recording_id} className="flex items-center justify-between gap-3 text-xs border-b border-border pb-2 last:border-0">
                        <div className="min-w-0 flex-1">
                          <p className="font-mono text-[11px] truncate text-foreground">
                            {r.device_serial ?? r.source_provenance?.replace(/^(upload:|mqtt:)/, "") ?? r.recording_id}
                          </p>
                          <p className="text-[10px] text-muted-foreground truncate">
                            {r.segment_name ?? "Unassigned segment"} ·{" "}
                            <span className={r.predicted_label === "leak" ? "text-[#EF4444] font-semibold" : "text-[#10B981]"}>
                              {r.predicted_label?.toUpperCase() ?? "—"}
                            </span>
                            {r.confidence != null ? ` (${(r.confidence * 100).toFixed(0)}%)` : ""}
                            {r.rms != null ? ` · RMS ${r.rms.toFixed(3)}` : ""}
                          </p>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <SeverityBadge level={r.severity_level} />
                          <div className="w-20">
                            <SeverityScoreBar score={r.severity_score} level={r.severity_level} />
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Pipeline Network Health */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                    <Network className="h-3.5 w-3.5" /> Pipeline Network Status
                  </CardTitle>
                  <Link href="/pipeline-network" className="text-[11px] text-[#22D3EE] hover:underline">Open Twin</Link>
                </div>
              </CardHeader>
              <CardContent>
                {pipelines.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-6 text-center">
                    No pipelines configured.{" "}
                    <Link href="/pipeline-network" className="text-[#22D3EE] underline">Initialize network</Link>.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {pipelines.map((p) => {
                      const segs = (Array.isArray(p.segments) ? p.segments : []) as Array<Record<string, unknown>>;
                      return (
                        <div key={String(p.id)} className="rounded border border-border bg-secondary/30 p-3 space-y-2">
                          <div className="flex items-center justify-between text-xs">
                            <span className="font-semibold text-foreground">{String(p.name)}</span>
                            <SeverityBadge level={String(p.overall_severity ?? "normal")} />
                          </div>
                          <div className="grid grid-cols-2 gap-1.5">
                            {segs.map((s) => (
                              <div key={String(s.id)} className="flex items-center justify-between rounded bg-card px-2 py-1 text-[11px] border border-border">
                                <span className="truncate max-w-[130px]">{String(s.name)}</span>
                                <SeverityBadge level={String(s.severity_level ?? "normal")} />
                              </div>
                            ))}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Active Alerts */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <Bell className="h-3.5 w-3.5" /> Unacknowledged Alerts ({alertsData?.total ?? 0})
                </CardTitle>
              </CardHeader>
              <CardContent>
                {activeAlerts.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-4 text-center">No active unacknowledged alerts.</p>
                ) : (
                  <div className="space-y-2">
                    {activeAlerts.map((a) => (
                      <div key={String(a.id)} className="flex items-center justify-between gap-2 text-xs py-1.5 border-b border-border last:border-0">
                        <div className="min-w-0">
                          <p className="font-medium truncate">{String(a.title ?? "Alert")}</p>
                          <p className="text-[10px] text-muted-foreground truncate">{String(a.message ?? "")}</p>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <Badge variant={a.severity === "critical" ? "critical" : "warning"} className="text-[10px]">
                            {String(a.severity)}
                          </Badge>
                          <Button variant="ghost" size="sm" className="h-6 px-2 text-[10px]" onClick={() => handleAck(String(a.id))}>
                            <Check className="h-3 w-3 mr-1" /> Ack
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Open Incidents */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                    <AlertTriangle className="h-3.5 w-3.5" /> Open Incidents ({incidents?.total ?? 0})
                  </CardTitle>
                  <Link href="/incidents" className="text-[11px] text-[#22D3EE] hover:underline">Manage</Link>
                </div>
              </CardHeader>
              <CardContent>
                {!incidents?.items?.length ? (
                  <p className="text-xs text-muted-foreground py-4 text-center">No open incidents.</p>
                ) : (
                  <div className="space-y-2">
                    {(incidents.items as Array<Record<string, unknown>>).map((item) => (
                      <Link
                        key={String(item.id)}
                        href={`/incidents/${String(item.id)}`}
                        className="flex items-center justify-between text-xs py-1.5 border-b border-border last:border-0 hover:bg-secondary/40 rounded px-1"
                      >
                        <span className="text-foreground font-medium truncate max-w-[260px]">{String(item.title ?? "—")}</span>
                        <div className="flex items-center gap-2">
                          <Badge variant="outline" className="text-[10px]">{String(item.category ?? "—")}</Badge>
                          <SeverityBadge level={String(item.priority ?? "medium")} />
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
