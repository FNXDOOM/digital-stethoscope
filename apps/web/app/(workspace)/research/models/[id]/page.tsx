"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import { api } from "@/lib/api";
import { useConfusionMatrices } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { FlaskConical, ArrowLeft, AlertCircle } from "lucide-react";
import Link from "next/link";

export default function ModelDetailPage() {
  const { id } = useParams<{ id: string }>();

  const { data: info, isLoading, isError } = useQuery({
    queryKey: qk.modelInfo(id),
    queryFn: () => api.hyperparameters().then(async (hp) => {
      const models = await api.models();
      const m = models.models.find((m) => m.id === id || m.algorithm === id);
      if (!m) throw new Error("Model not found");
      return { model: m, hyperparams: (hp as Record<string, unknown>)[id] ?? null };
    }),
    enabled: !!id,
  });

  const { data: cms } = useConfusionMatrices();
  const { data: comp } = useQuery({
    queryKey: qk.modelComparison(),
    queryFn: () => api.modelComparison(),
  });

  const { data: pcData } = useQuery({
    queryKey: ["models", "per-class"],
    queryFn: async () => {
      const r = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000"}/api/v1/models/per-class`);
      if (!r.ok) return null;
      return r.json();
    },
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError || !info) return <ErrorState title="Model not found" description={`No model with id '${id}'.`} />;

  const { model: m } = info;
  const cm = cms?.matrices?.[m.name];
  const labelNames = cms?.label_names ?? ["normal", "leak"];
  const holdout = comp?.data?.find((r) => r.model === m.name);

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Link href="/research/models">
          <Button variant="ghost" size="sm" className="gap-1"><ArrowLeft className="h-4 w-4" /> Back</Button>
        </Link>
        <div>
          <div className="flex items-center gap-2">
            <FlaskConical className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">{m.name}</h1>
            <Badge variant={m.status === "deployed" ? "healthy" : "warning"}>{m.status}</Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            Algorithm: <span className="font-mono">{m.algorithm}</span> ·
            Feature hash: <span className="font-mono text-[10px]">{m.feature_hash}</span> ·
            Features: {m.feature_count}
          </p>
        </div>
      </div>

      {/* Hold-out metrics */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
        {[
          ["Macro F1", m.holdout_metrics.macro_f1?.toFixed(4), "#22D3EE"],
          ["AUC", m.holdout_metrics.roc_auc?.toFixed(4), "#8B5CF6"],
          ["Accuracy", m.holdout_metrics.accuracy?.toFixed(4)],
          ["Bal. Acc.", m.holdout_metrics.balanced_accuracy?.toFixed(4)],
          ["CV F1", m.cv_metrics ? `${m.cv_metrics.f1_mean?.toFixed(3)}±${m.cv_metrics.f1_std?.toFixed(3)}` : "—"],
          ["CV AUC", m.cv_metrics?.roc_auc_mean?.toFixed(4) ?? "—"],
        ].map(([label, value, color]) => (
          <Card key={String(label)} className="bg-card border-border">
            <CardContent className="p-3 text-center">
              <p className="text-[10px] text-muted-foreground">{label}</p>
              <p className="text-lg font-mono font-semibold mt-0.5" style={{ color: color as string | undefined }}>
                {value ?? "—"}
              </p>
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Confusion matrix */}
      {cm ? (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Confusion Matrix (hold-out test)</CardTitle>
          </CardHeader>
          <CardContent>
            <table className="text-xs text-center">
              <thead>
                <tr>
                  <th className="p-2 text-muted-foreground" />
                  {labelNames.map((l) => <th key={l} className="p-2 font-medium capitalize">{l}</th>)}
                </tr>
              </thead>
              <tbody>
                {(cm as number[][]).map((row, ri) => (
                  <tr key={ri}>
                    <td className="p-2 font-medium text-muted-foreground capitalize text-left pr-4">{labelNames[ri]}</td>
                    {row.map((v, ci) => (
                      <td key={ci} className={`p-3 font-mono font-semibold rounded ${ri === ci ? "bg-[#10B981]/20 text-[#10B981]" : "bg-[#EF4444]/10 text-[#EF4444]"}`}>
                        {v}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      ) : (
        <Card className="bg-card border-border">
          <CardContent className="p-4 text-xs text-muted-foreground">Confusion matrix not available for this model.</CardContent>
        </Card>
      )}

      {/* Hyperparameters */}
      {info.hyperparams && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2"><CardTitle className="text-xs text-muted-foreground">Hyperparameters</CardTitle></CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-6 gap-y-2 text-xs sm:grid-cols-4">
            {Object.entries(info.hyperparams as Record<string, unknown>).map(([k, v]) => (
              <div key={k}><span className="text-muted-foreground">{k}:</span> <span className="font-mono">{String(v)}</span></div>
            ))}
          </CardContent>
        </Card>
      )}

      <div className="rounded border border-[#F59E0B]/30 bg-[#F59E0B]/5 px-4 py-2.5 text-xs text-[#F59E0B] flex gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        Metrics are from the held-out test set (n=206, recording-disjoint, seed=42).
        F1 is Macro F1-score for binary (leak/normal) classification.
      </div>
    </div>
  );
}
