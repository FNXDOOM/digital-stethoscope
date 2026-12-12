"use client";
import { useQuery } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { BarChart, ExternalLink } from "lucide-react";

export default function BenchmarksPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: qk.benchmarks(),
    queryFn: () => api.benchmarks(),
    staleTime: 10 * 60_000,
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError || !data) return <ErrorState title="Benchmarks unavailable" description="Run scripts/benchmark_application.py against the live server." />;

  const b = data as Record<string, unknown>;

  const rows: [string, string, string][] = [
    ["DSP Feature Extraction (in-process)", formatMs((b.dsp_feature_extraction_ms as Record<string,number>)?.median), formatMs((b.dsp_feature_extraction_ms as Record<string,number>)?.p95)],
    ["ML Inference (model-reported)", formatMs((b.inference_latency_ms as Record<string,number>)?.model_reported_median), "—"],
    ["ML Inference (API wall clock)", formatMs((b.inference_latency_ms as Record<string,number>)?.wall_median), formatMs((b.inference_latency_ms as Record<string,number>)?.wall_p95)],
    ["Upload → Result (full chain)", formatS((b.upload_to_result_s as Record<string,number>)?.median), "—"],
    ["API Health (remote DB RTT)", formatMs((b.api_health_latency_ms as Record<string,number>)?.median), formatMs((b.api_health_latency_ms as Record<string,number>)?.p95)],
    ["DSP Throughput", `${(b.dsp_throughput_signals_per_s as number)?.toFixed(1) ?? "—"} sig/s`, "—"],
  ];

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <BarChart className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Performance Benchmarks</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          Actual measurements from the running application ·
          Computational/API latency only — not physical sensor-to-alert latency
        </p>
        {typeof b.generated_at === "string" && (
          <p className="text-[10px] text-muted-foreground mt-0.5 font-mono">
            Generated: {b.generated_at}
          </p>
        )}
      </div>

      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Latency by Stage</CardTitle>
        </CardHeader>
        <CardContent>
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border">
                {["Stage", "Median", "p95"].map(h => (
                  <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {rows.map(([stage, med, p95]) => (
                <tr key={stage} className="hover:bg-secondary/30">
                  <td className="py-2 text-foreground">{stage}</td>
                  <td className="py-2 font-mono font-semibold text-[#22D3EE]">{med}</td>
                  <td className="py-2 font-mono text-muted-foreground">{p95}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {typeof b.environment === "object" && b.environment !== null && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Benchmark Environment</CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
            {Object.entries(b.environment as Record<string, string>).map(([k, v]) => (
              <div key={k}>
                <span className="text-muted-foreground capitalize">{k.replace(/_/g, " ")}:</span>{" "}
                <span className="font-mono">{String(v)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

function formatMs(v?: number) { return v != null ? `${v.toFixed(1)} ms` : "—"; }
function formatS(v?: number) { return v != null ? `${(v * 1000).toFixed(0)} ms` : "—"; }
