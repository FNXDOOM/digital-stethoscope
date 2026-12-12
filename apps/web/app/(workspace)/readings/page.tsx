"use client";
import { useState } from "react";
import { useReadings, useReadingDetail } from "@/lib/hooks";
import { api, ReadingItem } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { SeverityBadge, SeverityScoreBar } from "@/components/severity-badge";
import {
  Gauge, RefreshCw, AlertTriangle, Search, Activity, ShieldAlert, ArrowUpRight,
} from "lucide-react";
import { toast } from "sonner";
import { useRouter } from "next/navigation";
import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";

const SEVERITIES = ["all", "critical", "high", "medium", "low", "normal"];
const LABELS = ["all", "leak", "normal"];

export default function ReadingsPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const [severity, setSeverity] = useState("all");
  const [label, setLabel] = useState("all");
  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [escalating, setEscalating] = useState(false);

  const { data, isLoading, isError, refetch } = useReadings({
    severity: severity !== "all" ? severity : undefined,
    predicted_label: label !== "all" ? label : undefined,
    search: search.trim() || undefined,
    limit: 100,
  });

  const { data: detail, isLoading: detailLoading } = useReadingDetail(selectedId);

  const items = data?.items ?? [];
  const summary = data?.summary;

  const handleEscalate = async (recordingId: string) => {
    setEscalating(true);
    try {
      const res = await api.escalateReading(recordingId);
      toast.success(`Escalated to Incident (${res.priority})`, {
        action: { label: "View", onClick: () => router.push(`/incidents/${res.incident_id}`) },
      });
      qc.invalidateQueries({ queryKey: ["incidents"] });
      qc.invalidateQueries({ queryKey: ["alerts"] });
      qc.invalidateQueries({ queryKey: ["readings"] });
    } catch {
      toast.error("Sign in required to escalate readings", {
        action: { label: "Sign in", onClick: () => router.push("/sign-in") },
      });
    } finally {
      setEscalating(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Gauge className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Acoustic Readings & Severity Monitor</h1>
            <Badge variant="outline">{data?.total ?? 0} readings</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            Live processed acoustic windows with DSP quality metrics, ML leak predictions, and multi-factor severity scores
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link href="/acoustic-lab">
            <Button variant="cyan" size="sm">Analyze New Audio</Button>
          </Link>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* Severity KPI Strip */}
      {summary && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {[
            { label: "Total Analyzed", value: summary.total, color: "#22D3EE" },
            { label: "Critical Severity", value: summary.critical, color: "#EF4444" },
            { label: "High Severity", value: summary.high, color: "#F97316" },
            { label: "Medium Severity", value: summary.medium, color: "#F59E0B" },
            { label: "Normal", value: summary.normal, color: "#10B981" },
            { label: "Avg Severity Score", value: `${summary.avg_severity_score.toFixed(1)}/100`, color: summary.avg_severity_score >= 50 ? "#F59E0B" : "#10B981" },
          ].map((k) => (
            <Card key={k.label} className="bg-card border-border">
              <CardContent className="p-3.5">
                <p className="text-[11px] text-muted-foreground">{k.label}</p>
                <p className="text-xl font-mono font-semibold mt-1 tabular-nums" style={{ color: k.color }}>
                  {k.value}
                </p>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      {/* Filter bar */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[200px] max-w-xs">
          <Search className="h-3.5 w-3.5 text-muted-foreground absolute left-2.5 top-2" />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by ID, device, segment…"
            className="h-7 pl-8 text-xs bg-secondary border-border"
          />
        </div>
        <Select value={severity} onValueChange={setSeverity}>
          <SelectTrigger className="w-36 h-7 text-xs bg-secondary border-border">
            <SelectValue placeholder="Severity" />
          </SelectTrigger>
          <SelectContent>
            {SEVERITIES.map((s) => (
              <SelectItem key={s} value={s} className="text-xs capitalize">
                {s === "all" ? "All severities" : s}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={label} onValueChange={setLabel}>
          <SelectTrigger className="w-36 h-7 text-xs bg-secondary border-border">
            <SelectValue placeholder="Prediction" />
          </SelectTrigger>
          <SelectContent>
            {LABELS.map((l) => (
              <SelectItem key={l} value={l} className="text-xs capitalize">
                {l === "all" ? "All predictions" : l}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      {/* Table */}
      {isLoading ? <LoadingSkeleton rows={6} /> :
       isError ? <ErrorState title="Readings unavailable" description="Cannot fetch readings from backend." onRetry={() => refetch()} /> :
       items.length === 0 ? (
        <EmptyState
          icon={Gauge}
          title="No matching readings"
          description="Upload a WAV file in Acoustic Lab or run MQTT replay on the Devices page to stream acoustic readings."
        />
      ) : (
        <div className="rounded-lg border border-border overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["Reading", "Device / Segment", "Prediction", "Severity", "Score", "RMS / Peak", "Quality", "Mode", "Time", ""].map((h) => (
                  <th key={h} className="px-3 py-2.5 text-left font-medium text-muted-foreground whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.map((r: ReadingItem) => (
                <tr
                  key={r.recording_id}
                  onClick={() => setSelectedId(r.recording_id)}
                  className="bg-card hover:bg-secondary/50 cursor-pointer transition-colors"
                >
                  <td className="px-3 py-2.5">
                    <p className="font-mono text-[11px] max-w-[140px] truncate text-foreground">
                      {r.source_provenance?.replace(/^(upload:|mqtt:)/, "") || r.recording_id}
                    </p>
                    <p className="font-mono text-[10px] text-muted-foreground truncate max-w-[140px]">
                      {r.recording_id}
                    </p>
                  </td>
                  <td className="px-3 py-2.5">
                    <p className="font-mono text-[11px]">{r.device_serial ?? "direct upload"}</p>
                    <p className="text-[10px] text-muted-foreground truncate max-w-[140px]">
                      {r.segment_name ?? "Unassigned segment"}
                    </p>
                  </td>
                  <td className="px-3 py-2.5">
                    {r.predicted_label ? (
                      <div>
                        <span className={`font-semibold uppercase text-[11px] ${r.predicted_label === "leak" ? "text-[#EF4444]" : "text-[#10B981]"}`}>
                          {r.predicted_label}
                        </span>
                        {r.confidence != null && (
                          <span className="ml-1 font-mono text-[10px] text-muted-foreground">
                            {(r.confidence * 100).toFixed(1)}%
                          </span>
                        )}
                      </div>
                    ) : (
                      <span className="text-muted-foreground">—</span>
                    )}
                  </td>
                  <td className="px-3 py-2.5">
                    <SeverityBadge level={r.severity_level} />
                  </td>
                  <td className="px-3 py-2.5 w-28">
                    <SeverityScoreBar score={r.severity_score} level={r.severity_level} />
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[11px] whitespace-nowrap">
                    {r.rms != null ? r.rms.toFixed(3) : "—"} / {r.peak != null ? r.peak.toFixed(3) : "—"}
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge variant={r.quality_status === "valid" ? "healthy" : r.quality_status === "warning" || r.quality_status === "degraded" ? "warning" : "outline"}>
                      {r.quality_status ?? "—"}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground capitalize">{r.upload_mode}</td>
                  <td className="px-3 py-2.5 text-muted-foreground whitespace-nowrap">
                    {r.processed_at ? new Date(r.processed_at).toLocaleTimeString() : "—"}
                  </td>
                  <td className="px-3 py-2.5">
                    <ArrowUpRight className="h-3.5 w-3.5 text-muted-foreground" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Detail Inspection Dialog */}
      <Dialog open={!!selectedId} onOpenChange={(o) => !o && setSelectedId(null)}>
        <DialogContent className="sm:max-w-2xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle className="text-sm flex items-center gap-2">
              <Activity className="h-4 w-4 text-[#22D3EE]" />
              Reading Analysis & Severity Report
            </DialogTitle>
          </DialogHeader>

          {detailLoading || !detail ? (
            <LoadingSkeleton rows={4} />
          ) : (
            <div className="space-y-4 text-xs">
              <div className="flex items-center justify-between flex-wrap gap-2 border-b border-border pb-3">
                <div>
                  <p className="font-mono text-foreground font-semibold">{detail.recording_id}</p>
                  <p className="text-muted-foreground">
                    {detail.device_serial ? `Device ${detail.device_serial}` : "Direct Upload"}
                    {detail.segment_name ? ` · ${detail.segment_name}` : ""}
                    {detail.sampling_rate_hz ? ` · ${detail.sampling_rate_hz} Hz` : ""}
                    {detail.duration_seconds != null ? ` · ${detail.duration_seconds.toFixed(2)}s` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <SeverityBadge level={detail.severity_level} score={detail.severity_score} />
                  <Button
                    variant="destructive"
                    size="sm"
                    disabled={escalating}
                    onClick={() => handleEscalate(detail.recording_id)}
                  >
                    <ShieldAlert className="h-3.5 w-3.5 mr-1" />
                    {escalating ? "Escalating…" : "Escalate Incident"}
                  </Button>
                </div>
              </div>

              {/* Severity Breakdown */}
              <div className="rounded-lg border border-border bg-secondary/40 p-3 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-foreground">Severity Assessment</span>
                  <span className="font-mono font-semibold">{detail.severity_score.toFixed(1)} / 100</span>
                </div>
                <SeverityScoreBar score={detail.severity_score} level={detail.severity_level} />
                <ul className="list-disc pl-4 space-y-0.5 text-muted-foreground">
                  {detail.severity_factors.map((f, i) => <li key={i}>{f}</li>)}
                </ul>
                <p className="text-foreground pt-1">
                  <strong>Recommended Action:</strong> {detail.recommended_action}
                </p>
              </div>

              {/* Signal Quality & ML Prediction */}
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded border border-border p-3 space-y-1.5">
                  <p className="font-semibold text-muted-foreground">DSP Signal Quality</p>
                  <div className="flex justify-between"><span>Status</span><span className="font-mono">{detail.quality_status ?? "—"}</span></div>
                  <div className="flex justify-between"><span>RMS</span><span className="font-mono">{detail.rms?.toFixed(5) ?? "—"}</span></div>
                  <div className="flex justify-between"><span>Peak</span><span className="font-mono">{detail.peak?.toFixed(5) ?? "—"}</span></div>
                  <div className="flex justify-between"><span>DC Offset</span><span className="font-mono">{detail.dc_offset?.toFixed(5) ?? "—"}</span></div>
                  <div className="flex justify-between"><span>Clip Fraction</span><span className="font-mono">{detail.clip_fraction != null ? `${(detail.clip_fraction * 100).toFixed(2)}%` : "—"}</span></div>
                </div>

                <div className="rounded border border-border p-3 space-y-1.5">
                  <p className="font-semibold text-muted-foreground">ML Predictions</p>
                  {detail.predictions.length === 0 ? (
                    <p className="text-muted-foreground">No predictions stored.</p>
                  ) : (
                    detail.predictions.map((p, idx) => (
                      <div key={idx} className="flex items-center justify-between border-b border-border/50 pb-1 last:border-0">
                        <span className="font-mono">{String(p.model_name ?? p.model_algorithm ?? "Model")}</span>
                        <span>
                          <span className={`font-semibold uppercase ${p.predicted_label === "leak" ? "text-[#EF4444]" : "text-[#10B981]"}`}>
                            {String(p.predicted_label)}
                          </span>
                          {p.confidence != null && (
                            <span className="ml-1 font-mono text-muted-foreground">
                              ({(Number(p.confidence) * 100).toFixed(1)}%)
                            </span>
                          )}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </div>

              {/* Linked Incidents */}
              {detail.incidents.length > 0 && (
                <div className="rounded border border-border p-3 space-y-1.5">
                  <p className="font-semibold text-muted-foreground flex items-center gap-1">
                    <AlertTriangle className="h-3.5 w-3.5 text-[#F59E0B]" /> Linked Incidents
                  </p>
                  {detail.incidents.map((inc) => (
                    <Link
                      key={String(inc.id)}
                      href={`/incidents/${String(inc.id)}`}
                      className="flex items-center justify-between hover:bg-secondary/50 rounded px-2 py-1"
                    >
                      <span className="font-medium">{String(inc.title)}</span>
                      <Badge variant={inc.priority === "critical" ? "critical" : "warning"}>{String(inc.status)}</Badge>
                    </Link>
                  ))}
                </div>
              )}

              {/* Top Extracted Features */}
              {detail.features && detail.features.feature_names.length > 0 && (
                <div className="rounded border border-border p-3">
                  <p className="font-semibold text-muted-foreground mb-2">
                    Extracted Features ({detail.features.feature_count}D)
                  </p>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-4 gap-y-1 max-h-40 overflow-y-auto">
                    {detail.features.feature_names.map((fname, i) => (
                      <div key={fname} className="flex justify-between gap-2 text-[10px]">
                        <span className="font-mono text-muted-foreground truncate">{fname}</span>
                        <span className="font-mono text-[#22D3EE]">
                          {Number(detail.features!.feature_vector[i]).toFixed(3)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
