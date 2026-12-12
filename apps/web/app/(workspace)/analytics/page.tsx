"use client";
import { useSystemMetrics, useDatasetStats, useModelComparison, useIncidents, useModels } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { BarChart3, TrendingUp, Database, Zap, AlertTriangle, RefreshCw } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useQueryClient } from "@tanstack/react-query";

function Bar({ label, value, max, color }: { label: string; value: number; max: number; color: string }) {
  const pct = max > 0 ? Math.round((value / max) * 100) : 0;
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="w-32 truncate text-muted-foreground capitalize">{label.replace(/_/g, " ")}</span>
      <div className="flex-1 bg-secondary rounded-full h-2 overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
      <span className="w-16 text-right font-mono">{value.toLocaleString()}</span>
    </div>
  );
}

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

export default function AnalyticsPage() {
  const qc = useQueryClient();
  const { data: metrics, isLoading: mLoad } = useSystemMetrics();
  const { data: stats, isLoading: sLoad } = useDatasetStats();
  const { data: comp } = useModelComparison();
  const { data: incidents } = useIncidents({ limit: 100 });
  const { data: models } = useModels();

  const loading = mLoad || sLoad;

  const labels = stats?.labels ?? {};
  const datasets = stats?.datasets ?? {};
  const sensors = stats?.sensor_modalities ?? {};
  const sr = stats?.sampling_rates ?? {};

  const totalRec = metrics?.recordings.total ?? 0;
  const processed = metrics?.recordings.processed ?? 0;
  const totalPred = metrics?.predictions.total ?? 0;
  const openInc = metrics?.incidents.open ?? 0;
  const resolvedInc = metrics?.incidents.resolved ?? 0;

  const compRows = comp?.data ?? [];
  const bestModel = [...compRows].sort((a, b) => (b.macro_f1 ?? 0) - (a.macro_f1 ?? 0))[0];

  const incItems = (incidents?.items ?? []) as Array<Record<string, unknown>>;
  const incByStatus: Record<string, number> = {};
  const incByPriority: Record<string, number> = {};
  for (const inc of incItems) {
    const s = String(inc.status ?? "unknown");
    const p = String(inc.priority ?? "unknown");
    incByStatus[s] = (incByStatus[s] ?? 0) + 1;
    incByPriority[p] = (incByPriority[p] ?? 0) + 1;
  }

  const priorityColor: Record<string, string> = {
    critical: "#EF4444", high: "#F97316", medium: "#F59E0B", low: "#10B981",
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <BarChart3 className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Analytics</h1>
          </div>
          <p className="text-xs text-muted-foreground">
            Aggregated metrics from live database · Source: {stats?.source ?? "—"}
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => qc.invalidateQueries()}>
          <RefreshCw className="h-3.5 w-3.5" />
        </Button>
      </div>

      {loading ? <LoadingSkeleton rows={6} /> : (
        <>
          {/* KPI strip */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
            <KPI label="Total Recordings" value={totalRec.toLocaleString()} sub="in database" color="#22D3EE" />
            <KPI label="Processed" value={processed.toLocaleString()} sub={`${totalRec > 0 ? ((processed / totalRec) * 100).toFixed(0) : 0}% rate`} color="#10B981" />
            <KPI label="Predictions" value={totalPred.toLocaleString()} sub="all time" />
            <KPI label="Open Incidents" value={openInc} sub={`${resolvedInc} resolved`} color={openInc > 0 ? "#F59E0B" : undefined} />
            <KPI label="Best Model F1" value={bestModel?.macro_f1?.toFixed(3) ?? "—"} sub={bestModel?.model ?? "—"} color="#8B5CF6" />
            <KPI label="Models Loaded" value={models?.models.length ?? 0} sub={models?.primary_algorithm ?? "—"} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            {/* Dataset breakdown */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <Database className="h-3.5 w-3.5" /> Recordings by Dataset
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {Object.entries(datasets).length === 0 ? (
                  <p className="text-xs text-muted-foreground">No data in database yet. Run MQTT replay to populate.</p>
                ) : (
                  Object.entries(datasets)
                    .sort(([, a], [, b]) => (b as number) - (a as number))
                    .map(([ds, cnt]) => (
                      <Bar key={ds} label={ds} value={cnt as number}
                        max={Math.max(...Object.values(datasets) as number[])}
                        color="#22D3EE" />
                    ))
                )}
              </CardContent>
            </Card>

            {/* Label distribution */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground">Class Distribution</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {Object.entries(labels).length === 0 ? (
                  <p className="text-xs text-muted-foreground">No recordings with labels yet.</p>
                ) : (
                  Object.entries(labels).map(([lbl, cnt]) => {
                    const color = lbl === "leak" ? "#EF4444" : lbl === "normal" ? "#10B981" : "#F59E0B";
                    return (
                      <Bar key={lbl} label={lbl} value={cnt as number}
                        max={Math.max(...Object.values(labels) as number[])}
                        color={color} />
                    );
                  })
                )}
              </CardContent>
            </Card>

            {/* Sensor modalities */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground">Sensor Modalities</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {Object.entries(sensors).length === 0 ? (
                  <p className="text-xs text-muted-foreground">No sensor data yet.</p>
                ) : (
                  Object.entries(sensors)
                    .sort(([, a], [, b]) => (b as number) - (a as number))
                    .map(([s, cnt]) => (
                      <Bar key={s} label={s.replace(/_/g, " ")} value={cnt as number}
                        max={Math.max(...Object.values(sensors) as number[])}
                        color="#8B5CF6" />
                    ))
                )}
              </CardContent>
            </Card>

            {/* Sampling rates */}
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground">Sampling Rate Distribution</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2.5">
                {Object.entries(sr).length === 0 ? (
                  <p className="text-xs text-muted-foreground">No sampling rate data yet.</p>
                ) : (
                  Object.entries(sr)
                    .sort(([, a], [, b]) => (b as number) - (a as number))
                    .map(([rate, cnt]) => (
                      <Bar key={rate} label={`${parseInt(rate).toLocaleString()} Hz`}
                        value={cnt as number}
                        max={Math.max(...Object.values(sr) as number[])}
                        color="#F59E0B" />
                    ))
                )}
              </CardContent>
            </Card>
          </div>

          {/* Model leaderboard */}
          {compRows.length > 0 && (
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <TrendingUp className="h-3.5 w-3.5" /> Model Leaderboard (hold-out F1)
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-2">
                  {[...compRows]
                    .sort((a, b) => (b.macro_f1 ?? 0) - (a.macro_f1 ?? 0))
                    .map((r, i) => (
                      <div key={r.model} className="flex items-center gap-3 text-xs">
                        <span className="w-5 text-muted-foreground font-mono">{i + 1}</span>
                        <span className="w-32 font-medium truncate">{r.model}</span>
                        <div className="flex-1 bg-secondary rounded-full h-2 overflow-hidden">
                          <div className="h-full rounded-full bg-[#22D3EE]"
                            style={{ width: `${((r.macro_f1 ?? 0) * 100).toFixed(1)}%` }} />
                        </div>
                        <span className="w-14 text-right font-mono font-semibold text-[#22D3EE]">
                          {r.macro_f1?.toFixed(3) ?? "—"}
                        </span>
                        <span className="w-14 text-right font-mono text-muted-foreground">
                          {r.roc_auc?.toFixed(3) ?? "—"}
                        </span>
                      </div>
                    ))}
                </div>
                <p className="text-[10px] text-muted-foreground mt-3">
                  Source: research/publication_evidence/model_comparison.csv · N=1,146 binary
                </p>
              </CardContent>
            </Card>
          )}

          {/* Incidents by priority */}
          {incItems.length > 0 && (
            <Card className="bg-card border-border">
              <CardHeader className="pb-2">
                <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5" /> Incident Distribution (last 100)
                </CardTitle>
              </CardHeader>
              <CardContent className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-2">
                  <p className="text-[10px] text-muted-foreground uppercase tracking-wide mb-2">By Status</p>
                  {Object.entries(incByStatus).map(([s, n]) => (
                    <Bar key={s} label={s} value={n}
                      max={Math.max(...Object.values(incByStatus))}
                      color="#64748B" />
                  ))}
                </div>
                <div className="space-y-2">
                  <p className="text-[10px] text-muted-foreground uppercase tracking-wide mb-2">By Priority</p>
                  {Object.entries(incByPriority).map(([p, n]) => (
                    <Bar key={p} label={p} value={n}
                      max={Math.max(...Object.values(incByPriority))}
                      color={priorityColor[p] ?? "#64748B"} />
                  ))}
                </div>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
