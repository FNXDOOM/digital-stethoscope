"use client";
import { useFeatureImportance, useShap, useAblation } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { AlertCircle, Cpu } from "lucide-react";

function HBar({
  name, value, maxVal, color,
}: { name: string; value: number; maxVal: number; color: string }) {
  const pct = maxVal > 0 ? (Math.abs(value) / maxVal) * 100 : 0;
  return (
    <div className="flex items-center gap-2 text-xs">
      <span className="w-44 truncate text-muted-foreground font-mono text-[11px]" title={name}>
        {name}
      </span>
      <div className="flex-1 bg-secondary rounded-full h-2 overflow-hidden">
        <div className="h-full rounded-full" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
      <span className="w-16 text-right font-mono">{value.toFixed(4)}</span>
    </div>
  );
}

export default function FeatureAnalysisPage() {
  const { data: gain, isLoading: gLoad, isError: gErr } = useFeatureImportance();
  const { data: shap, isLoading: sLoad, isError: sErr } = useShap();
  const { data: abl } = useAblation();

  const loading = gLoad || sLoad;
  const err = gErr && sErr;

  if (loading) return <LoadingSkeleton rows={8} />;
  if (err) return <ErrorState title="Feature data unavailable" description="Backend not reachable." />;

  const gainFeatures = gain?.features ?? [];
  const gainValues = gain?.values ?? [];
  const shapFeatures = shap?.features ?? [];
  const shapValues = shap?.values ?? [];

  // Top 20 for readability
  const topGain = gainFeatures
    .map((f, i) => ({ name: f, value: gainValues[i] ?? 0 }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 20);

  const topShap = shapFeatures
    .map((f, i) => ({ name: f, value: shapValues[i] ?? 0 }))
    .sort((a, b) => b.value - a.value)
    .slice(0, 20);

  const maxGain = topGain[0]?.value ?? 1;
  const maxShap = topShap[0]?.value ?? 1;

  const ablRows = abl?.data ?? [];

  // Feature family breakdown from ablation
  const familyMap: Record<string, { n: number; f1: number; auc: number }> = {};
  for (const r of ablRows) {
    familyMap[r.family] = { n: r.n_features, f1: r.f1_mean, auc: r.auc_mean };
  }

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <Cpu className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Feature Analysis</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          78-feature schema · 6 families · Source: research/publication_evidence/
        </p>
      </div>

      <div className="rounded border border-[#22D3EE]/30 bg-[#22D3EE]/5 px-4 py-2.5 text-xs text-[#22D3EE] flex gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        Gain importance is from the LightGBM deployment artifact. SHAP values are approximated
        from tree explainer on the held-out test set. Neither is a causal attribution.
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        {/* Gain importance */}
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              LightGBM Gain Importance (top 20)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5">
            {topGain.length === 0 ? (
              <p className="text-xs text-muted-foreground">Not available.</p>
            ) : (
              topGain.map((f) => (
                <HBar key={f.name} name={f.name} value={f.value} maxVal={maxGain} color="#22D3EE" />
              ))
            )}
            {gain?.source && (
              <p className="text-[10px] text-muted-foreground pt-1">Source: {gain.source}</p>
            )}
          </CardContent>
        </Card>

        {/* SHAP importance */}
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              Mean |SHAP| (top 20)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-1.5">
            {topShap.length === 0 ? (
              <p className="text-xs text-muted-foreground">Not available.</p>
            ) : (
              topShap.map((f) => (
                <HBar key={f.name} name={f.name} value={f.value} maxVal={maxShap} color="#8B5CF6" />
              ))
            )}
            {shap?.note && (
              <p className="text-[10px] text-muted-foreground pt-1">{shap.note}</p>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Feature family ablation */}
      {ablRows.length > 0 && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">
              Feature Family Ablation (5-fold CV, leave-one-family-out)
            </CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  {["Family", "Features", "CV F1", "±", "Bal. Acc.", "AUC"].map(h => (
                    <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {[...ablRows].sort((a, b) => b.f1_mean - a.f1_mean).map((r) => (
                  <tr key={r.family} className="hover:bg-secondary/30">
                    <td className="py-2 font-mono capitalize">{r.family.replace(/_/g, " ")}</td>
                    <td className="py-2 font-mono text-muted-foreground">{r.n_features}</td>
                    <td className="py-2 font-mono font-semibold text-[#22D3EE]">{r.f1_mean.toFixed(3)}</td>
                    <td className="py-2 font-mono text-muted-foreground">{r.f1_std.toFixed(3)}</td>
                    <td className="py-2 font-mono text-muted-foreground">{r.bacc_mean.toFixed(3)}</td>
                    <td className="py-2 font-mono text-muted-foreground">{r.auc_mean.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-[10px] text-muted-foreground mt-2">
              Full 78-feature baseline included. Each row = model trained with that family removed.
            </p>
          </CardContent>
        </Card>
      )}

      {/* Feature family summary */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Feature Schema (78 features, 6 families)</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-3">
            {[
              { family: "Time-domain", prefix: "td_", count: 13, desc: "RMS, ZCR, crest factor, kurtosis…" },
              { family: "Frequency-domain", prefix: "fd_", count: 13, desc: "Spectral centroid, bandwidth, flatness…" },
              { family: "PSD features", prefix: "psd_", count: 7, desc: "Welch PSD peak, entropy, slope…" },
              { family: "Band energy", prefix: "be_", count: 8, desc: "Sub-band ratios 0–4 kHz" },
              { family: "Wavelet", prefix: "wt_", count: 25, desc: "5-level DWT energy + entropy" },
              { family: "Autocorrelation", prefix: "acf_", count: 12, desc: "ACF peak, lag, decay rate…" },
            ].map((fam) => (
              <div key={fam.family} className="rounded border border-border p-3">
                <p className="font-medium text-foreground">{fam.family}</p>
                <p className="font-mono text-[#22D3EE] text-xs mt-0.5">{fam.prefix}* · {fam.count} features</p>
                <p className="text-muted-foreground text-[11px] mt-1">{fam.desc}</p>
              </div>
            ))}
          </div>
          <p className="text-[10px] text-muted-foreground mt-3">
            Feature schema hash: <span className="font-mono">46065bbcb298891b</span> ·
            Registered in <span className="font-mono">ml/features/feature_registry.py</span>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
