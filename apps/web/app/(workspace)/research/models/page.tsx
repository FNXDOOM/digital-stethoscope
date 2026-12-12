"use client";
import { useModels, useModelComparison } from "@/lib/hooks";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { EmptyState } from "@/components/feedback/empty-state";
import { FlaskConical, ChevronRight, TrendingUp, RefreshCw } from "lucide-react";
import Link from "next/link";

export default function ModelsPage() {
  const { data: registry, isLoading, isError, refetch } = useModels();
  const { data: comparison } = useModelComparison();

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError) return (
    <ErrorState
      title="Model registry unavailable"
      description="Could not load model registry from the backend."
      onRetry={() => refetch()}
    />
  );

  const models = registry?.models ?? [];
  const compData = comparison?.data ?? [];

  // Merge comparison metrics into registry entries
  const enriched = models.map((m) => {
    const cmp = compData.find((r) => r.model === m.name);
    return { ...m, cmp };
  });

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <FlaskConical className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Model Registry</h1>
            <Badge variant={registry?.registry_available ? "healthy" : "outline"}>
              {registry?.registry_available ? "available" : "no models"}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            {models.length} model artifact{models.length !== 1 ? "s" : ""} loaded ·
            Primary: {registry?.primary_algorithm ?? "—"} ·
            Source: <span className="font-mono">results/models/</span>
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={() => refetch()}>
          <RefreshCw className="h-3.5 w-3.5 mr-1" /> Refresh
        </Button>
      </div>

      {models.length === 0 ? (
        <EmptyState
          icon={FlaskConical}
          title="No trained models loaded"
          description="Run python scripts/run_full_pipeline.py to train and serialize model artifacts."
        />
      ) : (
        <div className="rounded-lg border border-border overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["Model", "Algorithm", "Status", "Macro F1", "AUC", "CV F1", "Features", ""].map((h) => (
                  <th key={h} className="px-4 py-2.5 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {enriched.map((m) => (
                <tr key={m.id} className="bg-card hover:bg-secondary/50 transition-colors">
                  <td className="px-4 py-3 font-medium text-foreground">{m.name}</td>
                  <td className="px-4 py-3 font-mono text-muted-foreground text-[11px]">{m.algorithm}</td>
                  <td className="px-4 py-3">
                    <Badge variant={
                      m.status === "deployed" ? "healthy" :
                      m.status === "available" ? "warning" : "outline"
                    }>{m.status}</Badge>
                  </td>
                  <td className="px-4 py-3 font-mono text-[#22D3EE] font-semibold">
                    {m.holdout_metrics.macro_f1?.toFixed(3) ?? "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-muted-foreground">
                    {m.holdout_metrics.roc_auc?.toFixed(3) ?? "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-muted-foreground">
                    {m.cv_metrics ? `${m.cv_metrics.f1_mean?.toFixed(3)}±${m.cv_metrics.f1_std?.toFixed(3)}` : "—"}
                  </td>
                  <td className="px-4 py-3 font-mono text-muted-foreground">{m.feature_count}</td>
                  <td className="px-4 py-3">
                    <Link href={`/research/models/${m.id}`}>
                      <Button variant="ghost" size="icon" className="h-7 w-7">
                        <ChevronRight className="h-4 w-4" />
                      </Button>
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Full comparison including CNN from publication evidence */}
      {compData.length > 0 && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
              <TrendingUp className="h-3.5 w-3.5" />
              All Models — Hold-out Test (source: research/publication_evidence/)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  {["Model", "Accuracy", "Balanced Acc.", "Macro F1", "Precision", "Recall", "AUC"].map(h => (
                    <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {[...compData]
                  .sort((a, b) => (b.macro_f1 ?? 0) - (a.macro_f1 ?? 0))
                  .map((r) => (
                    <tr key={r.model} className="hover:bg-secondary/30">
                      <td className="py-2 font-medium text-foreground">{r.model}</td>
                      <td className="py-2 font-mono">{r.accuracy?.toFixed(3) ?? "—"}</td>
                      <td className="py-2 font-mono">{r.balanced_accuracy?.toFixed(3) ?? "—"}</td>
                      <td className="py-2 font-mono font-semibold text-[#22D3EE]">{r.macro_f1?.toFixed(3) ?? "—"}</td>
                      <td className="py-2 font-mono">{r.macro_precision?.toFixed(3) ?? "—"}</td>
                      <td className="py-2 font-mono">{r.macro_recall?.toFixed(3) ?? "—"}</td>
                      <td className="py-2 font-mono">{r.roc_auc?.toFixed(3) ?? "—"}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
            <p className="text-[10px] text-muted-foreground mt-3">
              N=1,146 binary (leak/normal) · Recording-disjoint hold-out · Seed 42 · Feature schema 46065bbcb298891b
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
