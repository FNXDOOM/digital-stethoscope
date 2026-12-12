"use client";
import { useState } from "react";
import { useReadings } from "@/lib/hooks";
import { SeverityBadge, SeverityScoreBar } from "@/components/severity-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { RefreshCw, Zap, AlertCircle } from "lucide-react";
import Link from "next/link";

export default function LeakDetectionPage() {
  const [labelFilter, setLabelFilter] = useState("all");
  const { data, isLoading, refetch } = useReadings({
    predicted_label: labelFilter !== "all" ? labelFilter : undefined,
    limit: 100,
  });

  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const summary = data?.summary;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Zap className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Leak Detection Intelligence</h1>
            <Badge variant="outline">{summary?.leaks_detected ?? 0} leaks detected</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            ML acoustic classification outputs with leak probability & severity scoring · {total} readings shown
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Select value={labelFilter} onValueChange={setLabelFilter}>
            <SelectTrigger className="w-36 h-8 text-xs bg-secondary border-border">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all" className="text-xs">All classes</SelectItem>
              <SelectItem value="leak" className="text-xs">Leaks only</SelectItem>
              <SelectItem value="normal" className="text-xs">Normal only</SelectItem>
            </SelectContent>
          </Select>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      <div className="rounded border border-[#F59E0B]/30 bg-[#F59E0B]/5 px-4 py-2.5 text-xs text-[#F59E0B] flex gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        Model scores are acoustic classification outputs — not confirmed physical leak diagnoses.
        Human verification is required before any maintenance action.
      </div>

      {isLoading ? <LoadingSkeleton rows={5} /> :
       items.length === 0 ? (
        <EmptyState
          icon={Zap}
          title="No processed readings"
          description="Upload a WAV in the Acoustic Lab or start MQTT dataset replay on the Devices page to generate predictions."
          action={
            <Link href="/acoustic-lab">
              <Button variant="cyan" size="sm">Open Acoustic Lab</Button>
            </Link>
          }
        />
      ) : (
        <div className="rounded-lg border border-border overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["Recording", "Device / Segment", "Prediction", "Leak Prob", "Severity", "Score", "Model", "RMS", "Processed"].map(h => (
                  <th key={h} className="px-3 py-2.5 text-left font-medium text-muted-foreground whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {items.map((r) => (
                <tr key={r.recording_id} className="bg-card hover:bg-secondary/50">
                  <td className="px-3 py-2.5 font-mono text-[11px] max-w-[140px] truncate">
                    {r.source_provenance?.replace(/^(upload:|mqtt:)/, "") || r.recording_id}
                  </td>
                  <td className="px-3 py-2.5">
                    <p className="font-mono text-[11px]">{r.device_serial ?? "upload"}</p>
                    <p className="text-[10px] text-muted-foreground truncate max-w-[130px]">{r.segment_name ?? "—"}</p>
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge variant={r.predicted_label === "leak" ? "critical" : "healthy"} className="uppercase text-[10px]">
                      {r.predicted_label ?? "unknown"}
                    </Badge>
                  </td>
                  <td className="px-3 py-2.5 font-mono">
                    {r.leak_probability != null ? `${(r.leak_probability * 100).toFixed(1)}%` : "—"}
                  </td>
                  <td className="px-3 py-2.5">
                    <SeverityBadge level={r.severity_level} />
                  </td>
                  <td className="px-3 py-2.5 w-28">
                    <SeverityScoreBar score={r.severity_score} level={r.severity_level} />
                  </td>
                  <td className="px-3 py-2.5 text-muted-foreground">{r.model_name ?? "—"}</td>
                  <td className="px-3 py-2.5 font-mono">{r.rms != null ? r.rms.toFixed(3) : "—"}</td>
                  <td className="px-3 py-2.5 text-muted-foreground whitespace-nowrap">
                    {r.processed_at ? new Date(r.processed_at).toLocaleString() : "—"}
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
