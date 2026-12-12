"use client";
import { useModelComparison, useCrossValidation, useAblation, useCrossDomain } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { FlaskConical, AlertCircle, Terminal } from "lucide-react";
import Link from "next/link";

/** Displays all completed ML experiments sourced from publication evidence CSVs. */
export default function ExperimentsPage() {
  const { data: comp, isLoading: cLoad, isError: cErr } = useModelComparison();
  const { data: cv, isLoading: cvLoad } = useCrossValidation();
  const { data: abl } = useAblation();
  const { data: cd } = useCrossDomain();

  if (cLoad || cvLoad) return <LoadingSkeleton rows={6} />;
  if (cErr) return <ErrorState title="Experiment data unavailable" description="Backend not reachable." />;

  const compRows = comp?.data ?? [];
  const cvRows = cv?.data ?? [];
  const ablRows = abl?.data ?? [];
  const cdRows = cd?.data ?? [];

  const experiments = [
    {
      id: "exp-holdout-eval",
      name: "Hold-out Evaluation",
      status: "completed",
      description: "Recording-disjoint hold-out evaluation across 6 classifiers on the binary leak/normal task.",
      seed: 42, nModels: compRows.length,
      metric: "Macro F1",
      best: compRows.length > 0 ? [...compRows].sort((a, b) => (b.macro_f1 ?? 0) - (a.macro_f1 ?? 0))[0] : null,
      source: "results/dsp/all_features.csv → model_comparison.csv",
    },
    {
      id: "exp-cv",
      name: "5-Fold Cross-Validation",
      status: "completed",
      description: "StratifiedGroupKFold (5 folds) across all classifiers. Groups = recording IDs, preventing data leakage.",
      seed: 42, nModels: cvRows.length,
      metric: "CV F1",
      best: cvRows.length > 0 ? [...cvRows].sort((a, b) => (b.f1_mean ?? 0) - (a.f1_mean ?? 0))[0] : null,
      source: "cross_validation.csv",
    },
    {
      id: "exp-ablation",
      name: "Feature Family Ablation",
      status: "completed",
      description: "Leave-one-family-out ablation across 6 feature families. Quantifies each family's contribution.",
      seed: 42, nModels: ablRows.length,
      metric: "Ablation F1",
      best: ablRows.length > 0 ? [...ablRows].sort((a, b) => (b.f1_mean ?? 0) - (a.f1_mean ?? 0))[0] : null,
      source: "ablation_results.csv",
    },
    {
      id: "exp-cross-domain",
      name: "Cross-Domain Transfer",
      status: "completed",
      description: "Train on one dataset (Dongguan / Hong Kong), test on the other. Measures sensor and site generalisation.",
      seed: 42, nModels: cdRows.length,
      metric: "Transfer F1",
      best: cdRows.length > 0
        ? [...cdRows].filter(r => r.train_dataset !== r.test_dataset).sort((a, b) => (b.macro_f1 ?? 0) - (a.macro_f1 ?? 0))[0]
        : null,
      source: "cross_domain_results.csv",
    },
  ];

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <FlaskConical className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Experiment Tracker</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          {experiments.length} completed experiments · Source: research/publication_evidence/ · Seed 42
        </p>
      </div>

      <div className="rounded border border-[#22D3EE]/30 bg-[#22D3EE]/5 px-4 py-2.5 text-xs text-[#22D3EE] flex gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        All results come from actual experiment artifacts. No fabricated values.
        Every metric traces to a CSV in <span className="font-mono ml-1">research/publication_evidence/</span>.
      </div>

      {/* Experiment cards */}
      <div className="space-y-4">
        {experiments.map((exp) => (
          <Card key={exp.id} className="bg-card border-border">
            <CardHeader className="pb-2">
              <div className="flex items-center justify-between">
                <CardTitle className="text-sm">{exp.name}</CardTitle>
                <Badge variant="healthy">{exp.status}</Badge>
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">{exp.description}</p>
            </CardHeader>
            <CardContent className="space-y-3">
              <div className="grid grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-4">
                <div><span className="text-muted-foreground">Seed:</span> <span className="font-mono">{exp.seed}</span></div>
                <div><span className="text-muted-foreground">Runs:</span> <span className="font-mono">{exp.nModels}</span></div>
                <div><span className="text-muted-foreground">Metric:</span> <span className="font-mono">{exp.metric}</span></div>
                <div>
                  <span className="text-muted-foreground">Source: </span>
                  <span className="font-mono text-[11px]">{exp.source}</span>
                </div>
              </div>

              {exp.best && (
                <div className="flex items-center gap-4 rounded bg-secondary/40 px-3 py-2 text-xs">
                  <span className="text-muted-foreground">Best run:</span>
                  <span className="font-semibold">
                    {(exp.best as Record<string, unknown>).model as string ??
                     (exp.best as Record<string, unknown>).family as string ?? "—"}
                  </span>
                  <span className="font-mono text-[#22D3EE] font-semibold">
                    F1 = {Number(
                      (exp.best as Record<string, unknown>).macro_f1 ??
                      (exp.best as Record<string, unknown>).f1_mean ?? 0
                    ).toFixed(3)}
                  </span>
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>

      {/* Hold-out results table */}
      {compRows.length > 0 && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Hold-out Results (all runs)</CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  {["Model", "Macro F1", "Accuracy", "AUC"].map(h => (
                    <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {[...compRows].sort((a, b) => (b.macro_f1 ?? 0) - (a.macro_f1 ?? 0)).map((r) => (
                  <tr key={r.model} className="hover:bg-secondary/30">
                    <td className="py-2 font-medium">
                      <Link href={`/research/models/${r.model.toLowerCase().replace(/\s+/g, "-")}`}
                        className="hover:text-[#22D3EE] hover:underline">
                        {r.model}
                      </Link>
                    </td>
                    <td className="py-2 font-mono font-semibold text-[#22D3EE]">{r.macro_f1?.toFixed(3) ?? "—"}</td>
                    <td className="py-2 font-mono">{r.accuracy?.toFixed(3) ?? "—"}</td>
                    <td className="py-2 font-mono">{r.roc_auc?.toFixed(3) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}

      {/* CV results table */}
      {cvRows.length > 0 && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">5-Fold CV Results</CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  {["Model", "CV F1 Mean", "±Std", "CV AUC"].map(h => (
                    <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {[...cvRows].sort((a, b) => (b.f1_mean ?? 0) - (a.f1_mean ?? 0)).map((r) => (
                  <tr key={r.model} className="hover:bg-secondary/30">
                    <td className="py-2 font-medium">{r.model}</td>
                    <td className="py-2 font-mono font-semibold text-[#22D3EE]">{r.f1_mean?.toFixed(3) ?? "—"}</td>
                    <td className="py-2 font-mono text-muted-foreground">{r.f1_std?.toFixed(3) ?? "—"}</td>
                    <td className="py-2 font-mono">{r.roc_auc_mean?.toFixed(3) ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-[10px] text-muted-foreground mt-2">
              StratifiedGroupKFold, groups = recording IDs, seed = 42
            </p>
          </CardContent>
        </Card>
      )}

      {/* Reproduction instructions */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
            <Terminal className="h-3.5 w-3.5" /> Reproduction
          </CardTitle>
        </CardHeader>
        <CardContent>
          <pre className="text-[11px] font-mono text-muted-foreground bg-secondary rounded p-3 overflow-x-auto whitespace-pre">
{`# Re-run all experiments (seed=42, recording-disjoint)
python scripts/run_full_pipeline.py

# Individual steps
python scripts/extract_all_features.py    # 1,140 WAV features
python scripts/extract_testbed.py         # 122 RAW features
python scripts/verify_scientific_evidence.py  # validate all metrics`}
          </pre>
        </CardContent>
      </Card>
    </div>
  );
}
