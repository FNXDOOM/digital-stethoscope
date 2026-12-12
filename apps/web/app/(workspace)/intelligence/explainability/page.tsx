"use client";
import { useShap, useFeatureImportance, useAblation } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { Brain, AlertCircle } from "lucide-react";

function HBar({
  label, value, max, color,
}: { label: string; value: number; max: number; color: string }) {
  const pct = max > 0 ? (value / max) * 100 : 0;
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="w-40 truncate text-muted-foreground font-mono" title={label}>{label}</span>
      <div className="flex-1 bg-secondary rounded-full h-2.5 overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="w-16 text-right font-mono text-foreground">{value.toFixed(4)}</span>
    </div>
  );
}

export default function ExplainabilityPage() {
  const { data: shap, isLoading: shapLoad, isError: shapErr } = useShap();
  const { data: fi, isLoading: fiLoad, isError: fiErr } = useFeatureImportance();
  const { data: abl } = useAblation();

  const loading = shapLoad || fiLoad;

  if (loading) return <LoadingSkeleton rows={8} />;

  const fiMax = Math.max(...(fi?.values ?? [1]));
  const shapMax = Math.max(...(shap?.values ?? [1]));

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <Brain className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Explainable AI Studio</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          LightGBM gain importance · SHAP global summaries · Feature-family ablation
        </p>
      </div>

      <div className="rounded-lg border border-[#F59E0B]/30 bg-[#F59E0B]/5 px-4 py-2.5 text-xs text-[#F59E0B] flex items-center gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0" />
        Feature importance and SHAP values indicate statistical association with the
        acoustic class label. They do not imply physical causation of pipe leakage.
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {/* LightGBM Gain */}
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              LightGBM Gain Importance (Top 20)
            </CardTitle>
            {fi && <p className="text-[10px] text-muted-foreground">Source: {fi.source}</p>}
          </CardHeader>
          <CardContent>
            {fiErr ? (
              <ErrorState compact title="Unavailable" description="Feature importance not generated." />
            ) : !fi ? (
              <p className="text-xs text-muted-foreground">Not available</p>
            ) : (
              <div className="space-y-1.5">
                {fi.features.slice(0, 20).map((name, i) => (
                  <HBar key={name} label={name} value={fi.values[i]} max={fiMax} color="#8B5CF6" />
                ))}
              </div>
            )}
          </CardContent>
        </Card>

        {/* SHAP */}
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              SHAP Global Importance — Mean |SHAP| (Top 20)
            </CardTitle>
            {shap && <p className="text-[10px] text-muted-foreground">{shap.note}</p>}
          </CardHeader>
          <CardContent>
            {shapErr ? (
              <ErrorState compact title="Unavailable" description="SHAP values not generated." />
            ) : !shap ? (
              <p className="text-xs text-muted-foreground">Not available</p>
            ) : (
              <div className="space-y-1.5">
                {shap.features.slice(0, 20).map((name, i) => (
                  <HBar key={name} label={name} value={shap.values[i]} max={shapMax} color="#F59E0B" />
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Ablation */}
      {abl && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              Feature-Family Ablation (LightGBM 5-fold CV)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  {["Family", "Features", "CV F1", "±SD", "Bal. Acc", "AUC"].map(h => (
                    <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {[...abl.data]
                  .sort((a, b) => (b.f1_mean ?? 0) - (a.f1_mean ?? 0))
                  .map((r) => (
                    <tr key={r.family} className="hover:bg-secondary/30">
                      <td className="py-2 font-mono capitalize">{(r.family as string).replace(/_/g, " ")}</td>
                      <td className="py-2 font-mono">{r.n_features}</td>
                      <td className="py-2 font-mono font-semibold text-[#22D3EE]">{(r.f1_mean as number).toFixed(3)}</td>
                      <td className="py-2 font-mono text-muted-foreground">{(r.f1_std as number).toFixed(3)}</td>
                      <td className="py-2 font-mono">{(r.bacc_mean as number)?.toFixed(3) ?? "—"}</td>
                      <td className="py-2 font-mono">{(r.auc_mean as number)?.toFixed(3) ?? "—"}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
