"use client";
import { useState, useRef } from "react";
import {
  useUploadSignal, useDspWaveform, useDspSpectrum, useDspPsd,
  useDspFeatures, useAcousticMemorySearch, useAnalyzeSignal,
  useDevices, usePipelines,
} from "@/lib/hooks";
import type { AnalyzeSignalResponse } from "@/lib/api";
import { SeverityBadge, SeverityScoreBar } from "@/components/severity-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { Waves, Upload, Cpu, FlaskConical, GitBranch, Download, AlertCircle, ShieldAlert, CheckCircle } from "lucide-react";
import ReactECharts from "echarts-for-react";
import Link from "next/link";
import { toast } from "sonner";

function WaveformChart({ times, samples, label }: { times: number[]; samples: number[]; label: string }) {
  const opt = {
    backgroundColor: "transparent",
    grid: { top: 24, bottom: 32, left: 48, right: 12 },
    xAxis: { type: "category" as const, data: times.map(t => t.toFixed(3)), name: "Time (s)",
      axisLabel: { color: "var(--instrument-muted)", fontSize: 10 }, nameTextStyle: { color: "var(--instrument-muted)", fontSize: 10 } },
    yAxis: { type: "value" as const, name: "Amplitude",
      axisLabel: { color: "var(--instrument-muted)", fontSize: 10 }, nameTextStyle: { color: "var(--instrument-muted)", fontSize: 10 },
      splitLine: { lineStyle: { color: "var(--instrument-line)" } } },
    series: [{ type: "line" as const, data: samples, lineStyle: { color: "var(--signal)", width: 1 },
      symbol: "none", sampling: "lttb" }],
    tooltip: { trigger: "axis" as const, backgroundColor: "var(--instrument)", borderColor: "var(--instrument-line)",
      textStyle: { color: "var(--instrument-ink)", fontSize: 12 } },
  };
  return (
    <div className="signal-instrument rounded-lg px-4 pb-2 pt-4">
      <p className="instrument-eyebrow mb-2 text-[var(--signal)]">{label}</p>
      <ReactECharts option={opt} style={{ height: 180 }} opts={{ renderer: "svg" }} />
    </div>
  );
}

function SpectrumChart({ freqs, mags, label }: { freqs: number[]; mags: number[]; label: string }) {
  const opt = {
    backgroundColor: "transparent",
    grid: { top: 24, bottom: 32, left: 56, right: 12 },
    xAxis: { type: "category" as const, data: freqs.map(f => f.toFixed(0)), name: "Frequency (Hz)",
      axisLabel: { color: "var(--instrument-muted)", fontSize: 10 }, nameTextStyle: { color: "var(--instrument-muted)", fontSize: 10 } },
    yAxis: { type: "value" as const, name: label.includes("PSD") ? "Power/Hz" : "Magnitude",
      axisLabel: { color: "var(--instrument-muted)", fontSize: 10 }, nameTextStyle: { color: "var(--instrument-muted)", fontSize: 10 },
      splitLine: { lineStyle: { color: "var(--instrument-line)" } } },
    series: [{ type: "line" as const, data: mags, lineStyle: { color: "#ffcd87", width: 1.5 },
      symbol: "none", areaStyle: { color: "rgba(255,205,135,0.12)" } }],
    tooltip: { trigger: "axis" as const, backgroundColor: "var(--instrument)", borderColor: "var(--instrument-line)",
      textStyle: { color: "var(--instrument-ink)", fontSize: 12 } },
  };
  return (
    <div className="signal-instrument rounded-lg px-4 pb-2 pt-4">
      <p className="instrument-eyebrow mb-2 text-[var(--signal-accent)]">{label}</p>
      <ReactECharts option={opt} style={{ height: 180 }} opts={{ renderer: "svg" }} />
    </div>
  );
}

export default function AcousticLabPage() {
  const [recordingId, setRecordingId] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<AnalyzeSignalResponse | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const [selectedDevice, setSelectedDevice] = useState("none");
  const [selectedSegment, setSelectedSegment] = useState("none");
  const fileInputRef = useRef<HTMLInputElement>(null);

  const upload = useUploadSignal();
  const analyze = useAnalyzeSignal();
  const { data: devicesData } = useDevices();
  const { data: pipelinesData } = usePipelines();

  const devices = (devicesData?.items ?? []) as Array<Record<string, unknown>>;
  const segments = ((pipelinesData?.items ?? []) as Array<Record<string, unknown>>).flatMap((p) =>
    Array.isArray(p.segments) ? (p.segments as Array<Record<string, unknown>>) : []
  );

  const waveform = useDspWaveform(recordingId);
  const spectrum = useDspSpectrum(recordingId);
  const psd = useDspPsd(recordingId);
  const features = useDspFeatures(recordingId);

  const fvec = (analysis?.features?.feature_vector ?? features.data?.feature_vector ?? null) as number[] | null;
  const acoustic = useAcousticMemorySearch(fvec, 5);

  const runAnalysis = async (rid: string) => {
    try {
      const res = await analyze.mutateAsync({
        recordingId: rid,
        body: {
          device_serial: selectedDevice !== "none" ? selectedDevice : undefined,
          segment_id: selectedSegment !== "none" ? selectedSegment : undefined,
          persist: true,
          auto_escalate: true,
        },
      });
      setAnalysis(res);
      toast.success(`Analyzed & saved (${res.severity.severity_level.toUpperCase()} severity · ${res.severity.severity_score.toFixed(0)}/100)`);
    } catch (e) {
      toast.error(e instanceof Error ? e.message : "Full analysis failed");
    }
  };

  const handleFile = async (file: File) => {
    setUploadError(null);
    setRecordingId(null);
    setAnalysis(null);
    if (!file.name.match(/\.(wav|flac)$/i)) {
      setUploadError("Only WAV and FLAC files are supported.");
      return;
    }
    try {
      const res = await upload.mutateAsync(file);
      setRecordingId(res.recording_id);
      await runAnalysis(res.recording_id);
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : "Upload failed");
    }
  };

  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) handleFile(file);
  };

  const handleInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  };

  const uploading = upload.isPending;
  const metaReady = !!recordingId;
  const dspLoading = waveform.isLoading || spectrum.isLoading || psd.isLoading;

  const exportCsv = () => {
    if (!waveform.data) return;
    const { times_s, samples } = waveform.data;
    const csv = ["time_s,amplitude", ...times_s.map((t, i) => `${t},${samples[i]}`)].join("\n");
    const a = document.createElement("a");
    a.href = `data:text/csv,${encodeURIComponent(csv)}`;
    a.download = `${recordingId}_waveform.csv`;
    a.click();
  };

  return (
    <div className="signal-enter mx-auto max-w-[92rem] space-y-6 pb-8">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <p className="instrument-eyebrow mb-2 flex items-center gap-2 text-primary"><Waves className="h-4 w-4" /> Signal analysis</p>
          <div className="mb-2 flex flex-wrap items-center gap-2">
            <h1>Acoustic Lab</h1>
            {recordingId && <Badge variant="outline" className="break-all text-[10px] font-mono">{recordingId}</Badge>}
          </div>
          <p className="text-sm text-muted-foreground">
            Inspect a recording&apos;s waveform, frequency spectrum and leak severity.
          </p>
        </div>
        <div className="flex items-center gap-2">
          {waveform.data && (
            <Button variant="outline" size="sm" onClick={exportCsv}>
              <Download className="h-3.5 w-3.5 mr-1" /> Export CSV
            </Button>
          )}
          <Button variant="outline" size="sm" asChild><Link href="/readings">Readings Monitor</Link></Button>
        </div>
      </div>

      {/* Optional Topology Binding */}
      <div className="flex flex-wrap items-center gap-3 text-xs">
        <div className="flex items-center gap-2">
          <label htmlFor="lab-sensor" className="text-muted-foreground">Attach to sensor:</label>
          <Select value={selectedDevice} onValueChange={setSelectedDevice}>
            <SelectTrigger id="lab-sensor" className="h-8 w-40 bg-card text-xs">
              <SelectValue placeholder="Direct upload" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none" className="text-xs">Direct upload (no device)</SelectItem>
              {devices.map((d) => (
                <SelectItem key={String(d.id)} value={String(d.device_serial)} className="text-xs">
                  {String(d.device_serial)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="lab-segment" className="text-muted-foreground">Pipeline segment:</label>
          <Select value={selectedSegment} onValueChange={setSelectedSegment}>
            <SelectTrigger id="lab-segment" className="h-8 w-40 bg-card text-xs">
              <SelectValue placeholder="No segment" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="none" className="text-xs">Unassigned segment</SelectItem>
              {segments.map((s) => (
                <SelectItem key={String(s.id)} value={String(s.id)} className="text-xs">
                  {String(s.name)}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Upload dropzone */}
      <div
        onDragOver={e => { e.preventDefault(); setIsDragOver(true); }}
        onDragLeave={() => setIsDragOver(false)}
        onDrop={handleDrop}
        className={`rounded-lg border border-dashed p-6 text-center transition-colors sm:p-10
          ${isDragOver ? "border-primary bg-accent" : "border-primary/40 bg-card"}
          ${uploading || analyze.isPending ? "pointer-events-none opacity-60" : ""}`}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".wav,.flac"
          className="hidden"
          onChange={handleInputChange}
        />
        <Upload className="mx-auto mb-3 h-6 w-6 text-primary" aria-hidden="true" />
        <p className="font-medium text-foreground" role="status">
          {uploading ? "Uploading…" : analyze.isPending ? "Analyzing recording…" : isDragOver ? "Drop the file here" : "Drop a WAV or FLAC recording"}
        </p>
        <p className="mt-1 text-xs text-muted-foreground">Max 50 MB · mono or stereo</p>
        <Button className="mt-4" disabled={uploading || analyze.isPending} onClick={() => fileInputRef.current?.click()}>
          Choose audio file
        </Button>
      </div>

      {uploadError && (
        <div className="rounded border border-[#EF4444]/30 bg-[#EF4444]/5 px-4 py-2.5 text-xs text-[#EF4444] flex items-center gap-2">
          <AlertCircle className="h-3.5 w-3.5" /> {uploadError}
        </div>
      )}

      {/* Severity + Multi-Model Consensus + Quality */}
      {analysis && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="border-primary/30 bg-card">
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <ShieldAlert className="h-3.5 w-3.5 text-primary" /> Acoustic Severity Assessment
                </CardTitle>
                <SeverityBadge level={analysis.severity.severity_level} score={analysis.severity.severity_score} />
              </div>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              <SeverityScoreBar score={analysis.severity.severity_score} level={analysis.severity.severity_level} />
              <ul className="list-disc pl-4 space-y-0.5 text-muted-foreground">
                {analysis.severity.factors.map((f, i) => <li key={i}>{f}</li>)}
              </ul>
              <p className="text-foreground pt-1">{analysis.severity.recommended_action}</p>
              {analysis.incident_id && (
                <Link href={`/incidents/${analysis.incident_id}`} className="inline-block text-[#EF4444] font-semibold hover:underline">
                  → Auto-created Incident {analysis.incident_id.slice(0, 8)}…
                </Link>
              )}
            </CardContent>
          </Card>

          <Card className="bg-card border-border">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                 <FlaskConical className="h-3.5 w-3.5 text-primary" /> Multi-Model Consensus
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {analysis.model_consensus.length === 0 ? (
                <p className="text-muted-foreground">No ML models available.</p>
              ) : (
                analysis.model_consensus.map((m) => (
                  <div key={m.model_algorithm} className="flex items-center justify-between border-b border-border/50 pb-1.5 last:border-0">
                    <div>
                      <p className="font-medium">{m.model_name}</p>
                      <p className="text-[10px] text-muted-foreground font-mono">{m.inference_ms.toFixed(1)} ms</p>
                    </div>
                    <div className="text-right">
                      <span className={`font-semibold uppercase ${m.predicted_label === "leak" ? "text-[#EF4444]" : "text-[#10B981]"}`}>
                        {m.predicted_label}
                      </span>
                      <p className="text-[10px] font-mono text-muted-foreground">
                        {m.confidence != null ? `${(m.confidence * 100).toFixed(1)}%` : "—"}
                      </p>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card className="bg-card border-border">
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <CheckCircle className="h-3.5 w-3.5 text-[#10B981]" /> Signal Quality Report
                </CardTitle>
                <Badge variant={analysis.quality.status === "valid" ? "healthy" : "warning"}>
                  {analysis.quality.status}
                </Badge>
              </div>
            </CardHeader>
            <CardContent className="grid grid-cols-2 gap-y-1.5 text-xs">
              <div><span className="text-muted-foreground">RMS:</span> <span className="font-mono">{analysis.quality.rms?.toFixed(4) ?? "—"}</span></div>
              <div><span className="text-muted-foreground">Peak:</span> <span className="font-mono">{analysis.quality.peak?.toFixed(4) ?? "—"}</span></div>
              <div><span className="text-muted-foreground">DC Offset:</span> <span className="font-mono">{analysis.quality.dc_offset?.toFixed(4) ?? "—"}</span></div>
              <div><span className="text-muted-foreground">Clip:</span> <span className="font-mono">{analysis.quality.clip_fraction != null ? `${(analysis.quality.clip_fraction * 100).toFixed(2)}%` : "—"}</span></div>
              {upload.data && (
                <>
                  <div><span className="text-muted-foreground">Rate:</span> <span className="font-mono">{upload.data.sampling_rate_hz} Hz</span></div>
                  <div><span className="text-muted-foreground">Duration:</span> <span className="font-mono">{upload.data.duration_seconds.toFixed(2)} s</span></div>
                </>
              )}
            </CardContent>
          </Card>
        </div>
      )}

      {/* DSP visualizations */}
      {metaReady && (
        <>
          {dspLoading && <LoadingSkeleton rows={4} />}

          {waveform.data && (
            <Card className="bg-card border-border">
              <CardContent className="pt-4">
                <WaveformChart
                  times={waveform.data.times_s}
                  samples={waveform.data.samples}
                  label={`Waveform${waveform.data.downsampled ? ` (downsampled ×${waveform.data.downsample_factor})` : ""}`}
                />
              </CardContent>
            </Card>
          )}

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {spectrum.data && (
              <Card className="bg-card border-border">
                <CardContent className="pt-4">
                  <SpectrumChart
                    freqs={spectrum.data.frequencies_hz}
                    mags={spectrum.data.magnitudes}
                    label={`FFT Magnitude (${spectrum.data.n_fft}-pt ${spectrum.data.window} window)`}
                  />
                </CardContent>
              </Card>
            )}
            {psd.data && (
              <Card className="bg-card border-border">
                <CardContent className="pt-4">
                  <SpectrumChart
                    freqs={psd.data.frequencies_hz}
                    mags={psd.data.psd}
                    label={`Welch PSD (peak ${psd.data.peak_freq_hz.toFixed(1)} Hz, total power ${psd.data.total_power.toFixed(4)})`}
                  />
                </CardContent>
              </Card>
            )}
          </div>

          {/* Features */}
          {features.data && (
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground flex items-center justify-between">
                  <span className="flex items-center gap-1.5">
                    <Cpu className="h-3.5 w-3.5" />
                    {features.data.feature_count} Features Extracted · {features.data.nan_count} NaNs ·
                    Config hash: <span className="font-mono">{features.data.config_hash}</span>
                  </span>
                  <Button variant="outline" size="sm" onClick={() => recordingId && runAnalysis(recordingId)} disabled={analyze.isPending}>
                    <FlaskConical className="h-3.5 w-3.5 mr-1" />
                    {analyze.isPending ? "Analyzing…" : "Re-run Analysis"}
                  </Button>
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-xs sm:grid-cols-4 max-h-64 overflow-y-auto">
                  {features.data.feature_names.map((name: string, i: number) => (
                    <div key={name} className="flex items-center justify-between gap-2">
                      <span className="text-muted-foreground font-mono text-[10px] truncate">{name}</span>
                       <span className="font-mono text-primary text-[10px] shrink-0">
                        {(features.data!.feature_vector[i] as number).toFixed(4)}
                      </span>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          {/* Similar recordings */}
          {acoustic.data?.results && acoustic.data.results.length > 0 && (
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <GitBranch className="h-3.5 w-3.5" /> Similar Acoustic Recordings (Qdrant top-5)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-border">
                      {["Score", "Recording", "Dataset", "Label", "SR"].map(h => (
                        <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {(acoustic.data.results as Array<Record<string, unknown>>).map((r, i) => (
                      <tr key={i} className="hover:bg-secondary/30">
                         <td className="py-1.5 font-mono text-primary">{typeof r.score === "number" ? r.score.toFixed(4) : "—"}</td>
                        <td className="py-1.5 font-mono text-[11px]">{String(r.recording_id ?? "—")}</td>
                        <td className="py-1.5 text-muted-foreground">{String(r.dataset ?? "—")}</td>
                        <td className="py-1.5">
                          <Badge variant={r.canonical_label === "leak" ? "critical" : "healthy"} className="text-[10px]">
                            {String(r.canonical_label ?? "—")}
                          </Badge>
                        </td>
                        <td className="py-1.5 font-mono text-muted-foreground">{r.sampling_rate_hz ? `${r.sampling_rate_hz} Hz` : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
