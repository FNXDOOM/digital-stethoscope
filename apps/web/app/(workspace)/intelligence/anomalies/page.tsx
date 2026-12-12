"use client";
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "@/lib/query-keys";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { AlertCircle, ShieldAlert, RefreshCw } from "lucide-react";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

interface AnomalyRow {
  model: string;
  accuracy: number | null;
  macro_f1: number | null;
  note?: string;
}

interface AnomalyEvent {
  id: string;
  event_type?: string;
  anomaly_type?: string;
  anomaly_score?: number;
  severity?: string;
  detected_at?: string;
  recording_id?: string;
  details?: Record<string, unknown>;
}

export default function AnomaliesPage() {
  // Pull anomaly batch results from the research artifacts endpoint
  const { data: benchmarks, isLoading: bLoad, isError: bErr } = useQuery({
    queryKey: qk.benchmarks(),
    queryFn: () => api.benchmarks(),
    staleTime: 10 * 60_000,
  });

  // Pull live anomaly events from the database
  const { data: events, isLoading: eLoad, refetch } = useQuery({
    queryKey: ["anomaly-events"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/system/events?limit=50`);
      if (!r.ok) return { items: [] };
      return r.json();
    },
    refetchInterval: 30_000,
  });

  const loading = bLoad || eLoad;

  const anomalyRows: AnomalyRow[] = (benchmarks as Record<string, unknown>)?.anomaly_detection
    ? ((benchmarks as Record<string, unknown>)?.anomaly_detection as AnomalyRow[])
    : [];

  const eventItems = (events?.items ?? []) as AnomalyEvent[];
  const anomalyEvents = eventItems.filter(
    (e) => (e.event_type ?? "").toLowerCase().includes("anomal") ||
            (e.event_type ?? "").toLowerCase().includes("alert")
  );

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <ShieldAlert className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Acoustic Anomaly Intelligence</h1>
          </div>
          <p className="text-xs text-muted-foreground">
            Isolation Forest & One-Class SVM · Normal-reference models · Batch evaluation results
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          <RefreshCw className="h-3.5 w-3.5" />
        </Button>
      </div>

      <div className="rounded border border-[#F59E0B]/30 bg-[#F59E0B]/5 px-4 py-2.5 text-xs text-[#F59E0B] flex gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        Anomaly models are trained on verified <em>normal</em> recordings only. Scores indicate
        unusual acoustic conditions — not confirmed physical leaks. Human verification required
        before any maintenance action.
      </div>

      {loading ? <LoadingSkeleton rows={4} /> : (
        <>
          {/* Batch evaluation results */}
          <Card className="bg-card border-border">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs text-muted-foreground">
                Batch Evaluation Results (research/publication_evidence/)
              </CardTitle>
            </CardHeader>
            <CardContent>
              {anomalyRows.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  Anomaly batch results not found in benchmarks endpoint.
                  CSV available at <span className="font-mono">research/publication_evidence/anomaly_detection_results.csv</span>.
                </p>
              ) : (
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-border">
                      {["Model", "Accuracy", "Macro F1", "Note"].map(h => (
                        <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {anomalyRows.map((r, i) => (
                      <tr key={i} className="hover:bg-secondary/30">
                        <td className="py-2 font-medium">{r.model}</td>
                        <td className="py-2 font-mono">{r.accuracy?.toFixed(3) ?? "—"}</td>
                        <td className="py-2 font-mono font-semibold text-[#22D3EE]">
                          {r.macro_f1?.toFixed(3) ?? "—"}
                        </td>
                        <td className="py-2 text-muted-foreground text-[11px]">{r.note ?? "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </CardContent>
          </Card>

          {/* Architecture overview */}
          <div className="grid gap-4 sm:grid-cols-2">
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground">Isolation Forest</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {[
                  ["Estimators", "200"],
                  ["Contamination", "0.10"],
                  ["Training data", "Normal recordings only"],
                  ["Decision", "Anomaly score threshold"],
                  ["Interpretability", "Low (ensemble)"],
                ].map(([k, v]) => (
                  <div key={String(k)} className="flex justify-between">
                    <span className="text-muted-foreground">{k}</span>
                    <span className="font-mono">{String(v)}</span>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground">One-Class SVM</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                {[
                  ["Kernel", "RBF"],
                  ["Nu", "0.10"],
                  ["Gamma", "scale"],
                  ["Training data", "Normal recordings only"],
                  ["Decision", "Support vector boundary"],
                ].map(([k, v]) => (
                  <div key={String(k)} className="flex justify-between">
                    <span className="text-muted-foreground">{k}</span>
                    <span className="font-mono">{String(v)}</span>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          {/* Live anomaly events from system_events table */}
          <Card className="bg-card border-border">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs text-muted-foreground flex items-center justify-between">
                <span>Anomaly System Events (live DB)</span>
                <Badge variant="outline">{anomalyEvents.length}</Badge>
              </CardTitle>
            </CardHeader>
            <CardContent>
              {anomalyEvents.length === 0 ? (
                <p className="text-xs text-muted-foreground">
                  No anomaly events recorded. Run MQTT dataset replay to generate predictions and events.
                </p>
              ) : (
                <div className="space-y-2">
                  {anomalyEvents.map((e) => (
                    <div key={e.id} className="flex items-center justify-between text-xs py-1 border-b border-border last:border-0">
                      <div>
                        <span className="font-mono capitalize">{e.event_type?.replace(/_/g, " ") ?? "—"}</span>
                        {e.anomaly_score != null && (
                          <span className="text-muted-foreground ml-2">
                            score: <span className="font-mono">{e.anomaly_score.toFixed(4)}</span>
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-2">
                        {e.severity && (
                          <Badge variant={e.severity === "critical" ? "critical" : e.severity === "warning" ? "warning" : "outline"}
                            className="text-[10px]">
                            {e.severity}
                          </Badge>
                        )}
                        <span className="text-muted-foreground">
                          {e.detected_at ? new Date(e.detected_at).toLocaleString() : "—"}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>

          {/* Limitations note */}
          <div className="rounded border border-border bg-secondary/40 px-4 py-3 text-xs text-muted-foreground">
            <p className="font-medium text-foreground mb-1">Implementation Note</p>
            <p>
              Per-recording anomaly inference via REST is not yet exposed. The models are trained and
              evaluated in <span className="font-mono">scripts/run_full_pipeline.py</span>.
              Batch results are stored in <span className="font-mono">research/publication_evidence/anomaly_detection_results.csv</span>.
              To add a live per-recording endpoint, implement <span className="font-mono">POST /api/v1/models/anomaly-score</span>
              using the serialized Isolation Forest artifact.
            </p>
          </div>
        </>
      )}
    </div>
  );
}
