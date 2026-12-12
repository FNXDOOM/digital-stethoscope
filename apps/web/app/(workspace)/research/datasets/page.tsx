"use client";
import { useDatasetStats, useDatasetInventory, useDatasetSplits } from "@/lib/hooks";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { Database, Download, RefreshCw, CheckCircle, Shield } from "lucide-react";

function LabelBar({ label, count, total }: { label: string; count: number; total: number }) {
  const pct = total > 0 ? (count / total) * 100 : 0;
  const color = label === "leak" ? "#EF4444" : label === "normal" ? "#10B981" : "#F59E0B";
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="w-28 text-muted-foreground capitalize">{label}</span>
      <div className="flex-1 bg-secondary rounded-full h-2.5 overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="w-10 text-right font-mono">{count.toLocaleString()}</span>
      <span className="w-10 text-right text-muted-foreground">{pct.toFixed(0)}%</span>
    </div>
  );
}

export default function DatasetsPage() {
  const { data: stats, isLoading, isError, refetch } = useDatasetStats();
  const { data: inventory } = useDatasetInventory();
  const { data: splits } = useDatasetSplits();

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError) return (
    <ErrorState title="Dataset data unavailable" description="Backend not reachable." onRetry={() => refetch()} />
  );

  const labels = stats?.labels ?? {};
  const datasets = stats?.datasets ?? {};
  const sensors = stats?.sensor_modalities ?? {};
  const sr = stats?.sampling_rates ?? {};
  const total = stats?.total_recordings ?? 0;
  const dur = stats?.duration_stats;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Database className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Dataset Intelligence Studio</h1>
          </div>
          <p className="text-xs text-muted-foreground">
            Source: <span className="font-mono">{stats?.source}</span>
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          <RefreshCw className="h-3.5 w-3.5 mr-1" /> Refresh
        </Button>
      </div>

      {/* Top metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Total Recordings", value: total.toLocaleString(), color: "#22D3EE" },
          { label: "Datasets", value: Object.keys(datasets).length },
          { label: "Sensor Modalities", value: Object.keys(sensors).length },
          { label: "Mean Duration", value: dur ? `${dur.mean.toFixed(1)}s` : "—" },
        ].map(({ label, value, color }) => (
          <Card key={label} className="bg-card border-border">
            <CardContent className="p-4">
              <p className="text-xs text-muted-foreground">{label}</p>
              <p className="text-2xl font-mono font-semibold mt-1" style={{ color: color as string | undefined }}>
                {value}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Class distribution */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Class Distribution</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2.5">
          {Object.entries(labels).map(([label, count]) => (
            <LabelBar key={label} label={label} count={count as number} total={total} />
          ))}
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        {/* Per-dataset */}
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Recordings by Dataset</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {Object.entries(datasets).map(([ds, cnt]) => (
              <div key={ds} className="flex items-center justify-between text-xs">
                <span className="font-mono capitalize">{ds.replace(/_/g, " ")}</span>
                <span className="font-mono font-semibold">{(cnt as number).toLocaleString()}</span>
              </div>
            ))}
          </CardContent>
        </Card>

        {/* Sensor distribution */}
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Sensor Modalities</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {Object.entries(sensors).map(([s, cnt]) => (
              <div key={s} className="flex items-center justify-between text-xs">
                <span className="text-muted-foreground capitalize">{s.replace(/_/g, " ")}</span>
                <span className="font-mono">{(cnt as number).toLocaleString()}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Sampling rate distribution */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Sampling Rate Distribution</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          {Object.entries(sr).map(([rate, cnt]) => (
            <div key={rate} className="text-xs">
              <span className="font-mono text-[#22D3EE]">{parseInt(rate).toLocaleString()} Hz</span>
              <span className="text-muted-foreground ml-1">({cnt as number})</span>
            </div>
          ))}
        </CardContent>
      </Card>

      {/* Split integrity */}
      {splits && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
              <Shield className="h-3.5 w-3.5" /> Data Leakage Verification
            </CardTitle>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
            {[
              ["Strategy", splits.strategy],
              ["Folds", splits.n_folds],
              ["Binary N", splits.total_binary_recordings],
              ["Groups", splits.n_groups],
              ["Train N", (splits.train as Record<string, unknown>)?.n],
              ["Test N", (splits.holdout_test as Record<string, unknown>)?.n],
              ["Group overlap", (splits.holdout_test as Record<string, unknown>)?.group_overlap_with_train],
              ["Leakage check", splits.leakage_check],
            ].map((entry) => {
              const k = entry[0]; const v = entry[1];
              return (
              <div key={String(k)}>
                <span className="text-muted-foreground">{String(k)}:</span>{" "}
                <span className={`font-mono ${v === "PASS" ? "text-[#10B981] font-semibold" : ""}`}>
                  {String(v ?? "—")}
                </span>
              </div>
            )})}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
