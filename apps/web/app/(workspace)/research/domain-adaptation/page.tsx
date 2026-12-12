"use client";
import { useCrossDomain } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { AlertCircle, TrendingDown } from "lucide-react";

export default function DomainAdaptationPage() {
  const { data, isLoading, isError } = useCrossDomain();

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError) return <ErrorState title="Cross-domain data unavailable" description="Backend not reachable." />;

  const rows = (data?.data ?? []) as unknown as Array<Record<string, unknown>>;
  const crossRows = rows.filter((r) => r.train_dataset !== r.test_dataset);
  const withinRows = rows.filter((r) => r.train_dataset === r.test_dataset);
  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <TrendingDown className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Cross-Domain Generalization</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          Dongguan ↔ Hong Kong transfer evaluation · Sensor and site variance quantified
        </p>
      </div>

      <div className="rounded border border-[#F59E0B]/30 bg-[#F59E0B]/5 px-4 py-2.5 text-xs text-[#F59E0B] flex gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0 mt-0.5" />
        Cross-domain degradation is expected: different sensor types, pipe materials and
        operating conditions. No transfer-learning adaptation method was applied.
      </div>

      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Cross-Dataset Transfer (Train → Test)</CardTitle>
        </CardHeader>
        <CardContent>
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-border">
                {["Model","Train Dataset","Test Dataset","Train N","Test N","Macro F1","Accuracy","AUC"].map(h=>(
                  <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {crossRows.map((r, i) => (
                <tr key={i} className="hover:bg-secondary/30">
                  <td className="py-2 font-medium">{String(r.model ?? "—")}</td>
                  <td className="py-2 font-mono text-[11px]">{String(r.train_dataset ?? "—")}</td>
                  <td className="py-2 font-mono text-[11px]">{String(r.test_dataset ?? "—")}</td>
                  <td className="py-2 font-mono">{String(r.train_n ?? "—")}</td>
                  <td className="py-2 font-mono">{r.test_n != null ? String(r.test_n) : "—"}</td>
                  <td className="py-2 font-mono font-semibold text-[#EF4444]">
                    {r.macro_f1 != null ? (r.macro_f1 as number).toFixed(3) : "—"}
                  </td>
                  <td className="py-2 font-mono">{r.accuracy != null ? (r.accuracy as number).toFixed(3) : "—"}</td>
                  <td className="py-2 font-mono">{r.roc_auc != null ? (r.roc_auc as number).toFixed(3) : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {withinRows.length > 0 && (
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs text-muted-foreground">Within-Dataset Performance</CardTitle>
          </CardHeader>
          <CardContent>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border">
                  {["Model","Dataset","Train N","Macro F1","AUC"].map(h=>(
                    <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {withinRows.map((r, i) => (
                  <tr key={i} className="hover:bg-secondary/30">
                    <td className="py-2 font-medium">{String(r.model ?? "—")}</td>
                    <td className="py-2 font-mono text-[11px]">{String(r.train_dataset ?? "—")}</td>
                    <td className="py-2 font-mono">{String(r.train_n ?? "—")}</td>
                    <td className="py-2 font-mono font-semibold text-[#10B981]">
                      {r.macro_f1 != null ? (r.macro_f1 as number).toFixed(3) : "—"}
                    </td>
                    <td className="py-2 font-mono">{r.roc_auc != null ? (r.roc_auc as number).toFixed(3) : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <p className="text-[10px] text-muted-foreground mt-2">
              Within-domain: LightGBM 5-fold CV. Dongguan=0.961 (n=1,000); HK=0.845 (n=140).
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
