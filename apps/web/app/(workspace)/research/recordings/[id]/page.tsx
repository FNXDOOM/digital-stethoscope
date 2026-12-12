"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { ArrowLeft, Waves, AlertCircle, ChevronRight } from "lucide-react";
import Link from "next/link";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

function labelColor(label?: string) {
  if (label === "leak") return "#EF4444";
  if (label === "normal") return "#10B981";
  return "#F59E0B";
}

export default function RecordingDetailPage() {
  const { id } = useParams<{ id: string }>();

  const { data, isLoading, isError } = useQuery({
    queryKey: qk.recording(id),
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/recordings/${id}`);
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json();
    },
    enabled: !!id,
  });

  const { data: features } = useQuery({
    queryKey: qk.recordingFeatures(id),
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/recordings/${id}/features`);
      if (!r.ok) return null;
      return r.json();
    },
    enabled: !!id,
  });

  const { data: quality } = useQuery({
    queryKey: qk.recordingQuality(id),
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/recordings/${id}/quality`);
      if (!r.ok) return null;
      return r.json();
    },
    enabled: !!id,
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError || !data) return <ErrorState title="Recording not found" description={`ID: ${id}`} />;

  const rec = data as Record<string, unknown>;
  const feat = features as null | {
    feature_count: number;
    feature_names: string[];
    feature_vector: number[];
    nan_count: number;
    extraction_seconds?: number;
    config_hash?: string;
  };
  const qual = quality as null | {
    status: string;
    rms: number | null;
    peak: number | null;
    dc_offset: number | null;
    std: number | null;
    clip_fraction: number | null;
    nan_count: number;
    issues: Array<{ code: string; severity: string; description: string }>;
  };

  const label = String(rec.canonical_label ?? "");

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Link href="/research/datasets">
          <Button variant="ghost" size="sm"><ArrowLeft className="h-4 w-4 mr-1" /> Datasets</Button>
        </Link>
        <div>
          <div className="flex items-center gap-2">
            <Waves className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Recording Detail</h1>
            {label && (
              <Badge
                variant={label === "leak" ? "critical" : label === "normal" ? "healthy" : "warning"}
              >
                {label}
              </Badge>
            )}
          </div>
          <p className="text-xs text-muted-foreground font-mono">{id}</p>
        </div>
      </div>

      {/* Core metadata */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Signal Metadata</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
          <div>
            <span className="text-muted-foreground">Label: </span>
            <span className="font-semibold font-mono" style={{ color: labelColor(label) }}>{label || "—"}</span>
          </div>
          {([
            ["Sensor", String(rec.sensor_modality ?? "—").replace(/_/g, " ")],
            ["Dataset", String(rec.dataset_id ?? "—")],
            ["Sampling rate", rec.sampling_rate_hz ? `${rec.sampling_rate_hz} Hz` : "—"],
            ["Duration", rec.duration_seconds != null ? `${(rec.duration_seconds as number).toFixed(3)} s` : "—"],
            ["Channels", String(rec.channel_count ?? "—")],
            ["Samples", rec.sample_count != null ? (rec.sample_count as number).toLocaleString() : "—"],
            ["Upload mode", String(rec.upload_mode ?? "—")],
            ["Quality status", String(rec.quality_status ?? "—")],
            ["Processing status", String(rec.processing_status ?? "—")],
            ["Provenance", String(rec.source_provenance ?? "—")],
            ["Created", rec.created_at ? new Date(String(rec.created_at)).toLocaleString() : "—"],
          ] as [string, string][]).map(([k, v]) => (
            <div key={k}>
              <span className="text-muted-foreground">{k}: </span>
              <span className="font-mono">{v}</span>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Quality report */}
      {qual && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground flex items-center justify-between">
              <span>Signal Quality</span>
              <Badge variant={qual.status === "valid" ? "healthy" : qual.status === "degraded" ? "warning" : "critical"}>
                {qual.status}
              </Badge>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
              {[
                ["RMS", qual.rms?.toFixed(6) ?? "—"],
                ["Peak", qual.peak?.toFixed(6) ?? "—"],
                ["DC offset", qual.dc_offset?.toFixed(6) ?? "—"],
                ["Std dev", qual.std?.toFixed(6) ?? "—"],
                ["Clip fraction", qual.clip_fraction != null ? `${(qual.clip_fraction * 100).toFixed(2)}%` : "—"],
                ["NaN count", qual.nan_count],
              ].map(([k, v]) => (
                <div key={String(k)}>
                  <span className="text-muted-foreground">{String(k)}: </span>
                  <span className="font-mono">{String(v)}</span>
                </div>
              ))}
            </div>
            {qual.issues && qual.issues.length > 0 && (
              <div className="space-y-1">
                <p className="text-[10px] text-muted-foreground uppercase tracking-wide">Quality Issues</p>
                {qual.issues.map((iss, i) => (
                  <div key={i} className="flex items-center gap-2 text-xs">
                    <AlertCircle className={`h-3.5 w-3.5 shrink-0 ${iss.severity === "error" ? "text-[#EF4444]" : "text-[#F59E0B]"}`} />
                    <span className="font-mono text-[11px]">{iss.code}</span>
                    <span className="text-muted-foreground">{iss.description}</span>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {/* Features */}
      {feat && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground flex items-center justify-between">
              <span>Extracted Features ({feat.feature_count})</span>
              <span className="font-mono text-[10px] text-muted-foreground">
                {feat.config_hash ? `hash: ${feat.config_hash}` : ""}
              </span>
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            <div className="grid grid-cols-2 gap-x-4 text-[11px] max-h-72 overflow-y-auto sm:grid-cols-3">
              {feat.feature_names.map((name, i) => (
                <div key={name} className="flex justify-between py-0.5 border-b border-border/40">
                  <span className="font-mono text-muted-foreground truncate pr-2">{name}</span>
                  <span className="font-mono shrink-0">
                    {feat.feature_vector[i] != null
                      ? Math.abs(feat.feature_vector[i]) < 0.001
                        ? feat.feature_vector[i].toExponential(3)
                        : feat.feature_vector[i].toFixed(4)
                      : "NaN"}
                  </span>
                </div>
              ))}
            </div>
            {feat.nan_count > 0 && (
              <p className="text-xs text-[#F59E0B]">
                {feat.nan_count} NaN value{feat.nan_count !== 1 ? "s" : ""} in feature vector
              </p>
            )}
            {feat.extraction_seconds && (
              <p className="text-[10px] text-muted-foreground">
                Extracted in {feat.extraction_seconds.toFixed(3)} s
              </p>
            )}
          </CardContent>
        </Card>
      )}

      {/* Acoustic Lab link */}
      <div className="rounded border border-[#22D3EE]/30 bg-[#22D3EE]/5 px-4 py-2.5 text-xs text-[#22D3EE] flex items-center justify-between gap-3">
        <span>
          Visualize waveform, spectrum, PSD and spectrogram for this recording in the{" "}
          <strong>Acoustic Laboratory</strong>.
        </span>
        <Link href="/acoustic-lab">
          <Button variant="outline" size="sm" className="shrink-0 border-[#22D3EE]/40 text-[#22D3EE] hover:bg-[#22D3EE]/10">
            Open Lab <ChevronRight className="h-3.5 w-3.5 ml-1" />
          </Button>
        </Link>
      </div>
    </div>
  );
}
