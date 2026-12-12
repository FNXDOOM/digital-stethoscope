"use client";
import {
  useSystemHealth, useSystemMetrics, useMqttHealth, useModels,
  useIncidents, useReadings, useAlerts, useAcknowledgeAlert, usePipelines, useDspWaveform,
} from "@/lib/hooks";
import { DataSourceIndicator } from "@/components/layout/data-source-indicator";
import { SeverityBadge, SeverityScoreBar } from "@/components/severity-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SignalPreview } from "@/components/signal-preview";
import {
  ArrowUpRight, AlertTriangle, RefreshCw, CheckCircle, Gauge, Network, Bell, Check, Waves,
} from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import { useRouter } from "next/navigation";

function KPI({ label, value, sub }: { label: string; value: string | number; sub?: string }) {
  return (
    <div className="min-w-0 bg-card p-4">
        <p className="instrument-eyebrow text-muted-foreground">{label}</p>
        <p className="mt-2 break-words font-mono text-xl font-medium tabular-nums text-primary">
          {value}
        </p>
        <p className="mt-0.5 min-h-[1.5em] text-[10px] text-muted-foreground">{sub}</p>
    </div>
  );
}

function requestFailed(query: { errorUpdatedAt: number; dataUpdatedAt: number }) {
  // A retry can clear the current error before a successful response arrives.
  return query.errorUpdatedAt > query.dataUpdatedAt;
}

const unavailable = "Data unavailable";

export default function OverviewPage() {
  const router = useRouter();
  const healthQuery = useSystemHealth();
  const metricsQuery = useSystemMetrics();
  const mqttQuery = useMqttHealth();
  const modelsQuery = useModels();
  const incidentsQuery = useIncidents({ status: "open", limit: 6 });
  const readingsQuery = useReadings({ limit: 8 });
  const alertsQuery = useAlerts({ is_acknowledged: false, limit: 6 });
  const pipelinesQuery = usePipelines();
  const ackAlert = useAcknowledgeAlert();

  const { data: health, isFetching, refetch } = healthQuery;
  const { data: mqtt } = mqttQuery;
  const { data: models } = modelsQuery;
  const { data: incidents } = incidentsQuery;
  const { data: readingsData } = readingsQuery;
  const { data: alertsData } = alertsQuery;
  const { data: pipelinesData } = pipelinesQuery;
  const readingsError = requestFailed(readingsQuery);
  const pipelinesError = requestFailed(pipelinesQuery);
  const alertsError = requestFailed(alertsQuery);
  const incidentsError = requestFailed(incidentsQuery);
  const metricsError = requestFailed(metricsQuery);

  const rec = metricsQuery.data?.recordings;
  const inc = metricsQuery.data?.incidents;
  const primary = models?.primary_algorithm ?? "—";
  const sevSummary = readingsData?.summary;
  const recentReadings = readingsData?.items ?? [];
  const latestReading = recentReadings[0];
  const waveform = useDspWaveform(latestReading?.recording_id ?? null);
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
    <div className="signal-enter mx-auto max-w-[92rem] space-y-6 pb-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="instrument-eyebrow mb-2 text-primary">Monitoring workspace</p>
          <div className="mb-2 flex flex-wrap items-center gap-3">
            <h1>Signal overview</h1>
            {health && (
              <Badge variant={health.status === "healthy" ? "healthy" : "warning"}>
                {health.status}
              </Badge>
            )}
             {requestFailed(healthQuery) && <Badge variant="outline">Service health: {unavailable}</Badge>}
          </div>
          <p className="text-sm text-muted-foreground">
            Acoustic readings and leak detection across your pipeline network
            {health ? ` · Uptime ${Math.round(health.uptime_seconds / 60)}m` : ""}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="md:hidden"><DataSourceIndicator /></div>
          <Button variant="outline" size="icon" onClick={() => refetch()} disabled={isFetching} aria-label="Refresh service health">
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      <section aria-labelledby="recording-heading" className="signal-instrument rounded-lg px-4 py-5 sm:p-6 lg:p-8">
        <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="instrument-eyebrow mb-1 flex items-center gap-2 text-[var(--signal)]">
              <Waves className="h-4 w-4" aria-hidden="true" /> Signal monitor
            </p>
            <h2 id="recording-heading" className="break-words font-[family-name:var(--display-font)] text-3xl sm:text-4xl">
              {latestReading?.segment_name ?? "Latest recording"}
            </h2>
            <p className="mt-1 break-words text-xs text-[var(--instrument-muted)]" aria-live="polite">
               {readingsError || requestFailed(waveform) ? unavailable :
                 !readingsData ? "Checking for recordings…" :
                 !latestReading ? "No recordings yet. Upload audio to begin." :
                 !waveform.data ? "Loading waveform…" :
                 `${latestReading.device_serial ?? "Acoustic recording"} · ${waveform.data.duration_seconds.toFixed(2)} s · ${waveform.data.sampling_rate_hz.toLocaleString()} Hz`}
            </p>
          </div>
          {latestReading && <SeverityBadge level={latestReading.severity_level} className="bg-card text-foreground" />}
        </div>
        <SignalPreview waveform={waveform.data} />
        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--instrument-line)] pt-4">
          <p className="text-xs text-[var(--instrument-muted)]">Inspect a waveform, spectrum and leak assessment in the lab.</p>
          <Button asChild className="bg-[var(--signal)] text-[var(--instrument)] hover:bg-[var(--instrument-ink)]">
            <Link href="/acoustic-lab">Open Acoustic Lab <ArrowUpRight aria-hidden="true" /></Link>
          </Button>
        </div>
      </section>

       <div className="space-y-6">
          {/* KPI row */}
          <div className="grid grid-cols-2 gap-px overflow-hidden rounded-lg border bg-border sm:grid-cols-3 xl:grid-cols-6">
            <KPI
              label="Analyzed Readings"
              value={sevSummary?.total.toLocaleString() ?? rec?.processed.toLocaleString() ?? "—"}
               sub={rec && !metricsError ? `${rec.total} total records` :
                 !sevSummary && (readingsError || metricsError) ? unavailable : undefined}
            />
            <KPI
              label="Critical / High Leaks"
              value={sevSummary ? (sevSummary.critical + sevSummary.high).toLocaleString() : "—"}
               sub={readingsError ? unavailable : sevSummary && `${sevSummary.leaks_detected} total leaks`}
            />
            <KPI
              label="Avg Severity Score"
              value={sevSummary ? sevSummary.avg_severity_score.toFixed(1) : "—"}
               sub={readingsError ? unavailable : "out of 100"}
            />
            <KPI
              label="Open Incidents"
              value={inc?.open.toLocaleString() ?? "—"}
               sub={metricsError ? unavailable : inc && `${inc.resolved} resolved`}
            />
            <KPI
              label="MQTT Stream"
              value={mqtt?.processed?.toLocaleString() ?? "—"}
               sub={requestFailed(mqttQuery) ? unavailable : mqtt && (mqtt.mqtt?.connected ? "Broker connected" : "Broker disconnected")}
            />
            <KPI
              label="Active Model"
              value={primary}
               sub={requestFailed(modelsQuery) ? unavailable : models && `${models.models.length} models ready`}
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
           <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                    <Gauge className="h-3.5 w-3.5 text-[#22D3EE]" /> Live Acoustic Severity Distribution
                  </CardTitle>
                  <Link href="/readings" className="text-xs text-primary hover:underline">
                    Open Readings Monitor →
                  </Link>
                </div>
              </CardHeader>
               {readingsError && sevSummary && (
                 <p className="px-5 pb-2 text-xs text-muted-foreground">{unavailable} · Showing last severity totals</p>
               )}
               {sevSummary ? (
                 <CardContent className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-5">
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
               ) : (
                 <CardContent>
                   <p className="py-4 text-center text-xs text-muted-foreground">
                     {readingsError ? unavailable : "Loading severity totals…"}
                   </p>
                 </CardContent>
               )}
           </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Live Readings & Severity */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between">
                  <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                    <Gauge className="h-3.5 w-3.5" /> Latest Acoustic Readings
                  </CardTitle>
                  <Link href="/readings" className="text-xs text-primary hover:underline">View all</Link>
                </div>
              </CardHeader>
              <CardContent>
                {recentReadings.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-6 text-center">
                   {readingsError ? unavailable : !readingsData ? "Loading readings…" : <>No analyzed readings yet. Upload a recording in{" "}
                    <Link href="/acoustic-lab" className="text-primary underline">Acoustic Lab</Link>{" "}
                    or stream sensor telemetry from{" "}
                    <Link href="/devices" className="text-primary underline">Devices</Link>.</>}
                  </p>
                ) : (
                   <div className="space-y-2.5">
                     {readingsError && <p className="text-xs text-muted-foreground">{unavailable} · Showing last readings</p>}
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
                  <Link href="/pipeline-network" className="text-xs text-primary hover:underline">Open Twin</Link>
                </div>
              </CardHeader>
              <CardContent>
                {pipelines.length === 0 ? (
                  <p className="text-xs text-muted-foreground py-6 text-center">
                   {pipelinesError ? unavailable : !pipelinesData ? "Loading pipeline status…" : <>No pipelines configured.{" "}
                    <Link href="/pipeline-network" className="text-primary underline">Initialize network</Link>.</>}
                  </p>
                ) : (
                   <div className="space-y-3">
                     {pipelinesError && <p className="text-xs text-muted-foreground">{unavailable} · Showing last pipeline status</p>}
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
                  <Bell className="h-3.5 w-3.5" /> Unacknowledged Alerts {alertsData && `(${alertsData.total})`}
                </CardTitle>
              </CardHeader>
              <CardContent>
                {activeAlerts.length === 0 ? (
                   <p className="text-xs text-muted-foreground py-4 text-center">{alertsError ? unavailable : alertsData ? "No active unacknowledged alerts." : "Loading alerts…"}</p>
                ) : (
                   <div className="space-y-2">
                     {alertsError && <p className="text-xs text-muted-foreground">{unavailable} · Showing last alerts</p>}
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
                  <AlertTriangle className="h-3.5 w-3.5" /> Open Incidents {incidents && `(${incidents.total})`}
                  </CardTitle>
                  <Link href="/incidents" className="text-xs text-primary hover:underline">Manage</Link>
                </div>
              </CardHeader>
              <CardContent>
                {!incidents?.items?.length ? (
                   <p className="text-xs text-muted-foreground py-4 text-center">{incidentsError ? unavailable : incidents ? "No open incidents." : "Loading incidents…"}</p>
                ) : (
                   <div className="space-y-2">
                     {incidentsError && <p className="text-xs text-muted-foreground">{unavailable} · Showing last incidents</p>}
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
       </div>
    </div>
  );
}
