"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { Database, ArrowLeft } from "lucide-react";
import Link from "next/link";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

const DATASET_META: Record<string, { doi?: string; license?: string; citation?: string }> = {
  dongguan: { doi: "10.5281/zenodo.18631450", license: "Creative Commons (see Zenodo)", citation: "Dongguan Water Supply Network acoustic leakage dataset, Zenodo." },
  hong_kong: { doi: "10.17632/hkn8mxcjyz.1", license: "CC BY 4.0", citation: "HK water distribution network, Mendeley Data." },
  experimental_testbed: { doi: "10.17632/xw44wv2g88.2", license: "CC BY 4.0", citation: "Leak simulations testbed, Mendeley Data." },
};

export default function DatasetDetailPage() {
  const { id } = useParams<{ id: string }>();

  const { data, isLoading, isError } = useQuery({
    queryKey: ["datasets", id, "recordings"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/datasets/${id}/recordings?limit=50`);
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json();
    },
    enabled: !!id,
  });

  const { data: stats } = useQuery({
    queryKey: ["datasets", id, "stats"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/datasets/statistics`);
      if (!r.ok) return null;
      const s = await r.json();
      return s;
    },
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError) return <ErrorState title="Dataset not found" description={`Dataset key: ${id}`} />;

  const recordings = (data?.items ?? []) as Array<Record<string, unknown>>;
  const total = data?.total ?? 0;
  const meta = DATASET_META[id] ?? {};

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Link href="/research/datasets"><Button variant="ghost" size="sm"><ArrowLeft className="h-4 w-4 mr-1" /> Back</Button></Link>
        <div>
          <div className="flex items-center gap-2">
            <Database className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold capitalize">{String(id).replace(/_/g," ")}</h1>
          </div>
          {meta.doi && <p className="text-xs text-muted-foreground">DOI: <span className="font-mono">{meta.doi}</span> · {meta.license}</p>}
        </div>
      </div>

      {meta.citation && (
        <div className="rounded border border-border bg-secondary/40 px-4 py-2.5 text-xs text-muted-foreground">
          <span className="font-medium">Citation: </span>{meta.citation}
        </div>
      )}

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <Card className="bg-card border-border">
          <CardContent className="p-4 text-center">
            <p className="text-xs text-muted-foreground">In Database</p>
            <p className="text-2xl font-mono font-semibold text-[#22D3EE]">{total.toLocaleString()}</p>
          </CardContent>
        </Card>
      </div>

      {recordings.length === 0 ? (
        <EmptyState
          icon={Database}
          title="No recordings in database"
          description="Run the pipeline to load dataset metadata into PostgreSQL."
        />
      ) : (
        <div className="rounded-lg border border-border overflow-hidden">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["Recording ID","Label","Sampling Rate","Duration","Status"].map(h => (
                  <th key={h} className="px-4 py-2.5 text-left font-medium text-muted-foreground">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {recordings.map((r) => (
                <tr key={String(r.id)} className="bg-card hover:bg-secondary/50">
                  <td className="px-4 py-3 font-mono text-[11px]">{String((r.original_recording_id ?? r.id ?? "—")).slice(0,25)}</td>
                  <td className="px-4 py-3">
                    <span className={`font-semibold ${r.canonical_label === "leak" ? "text-[#EF4444]" : r.canonical_label === "normal" ? "text-[#10B981]" : "text-[#F59E0B]"}`}>
                      {String(r.canonical_label ?? "—")}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono">{r.sampling_rate_hz ? `${r.sampling_rate_hz} Hz` : "—"}</td>
                  <td className="px-4 py-3 font-mono">{r.duration_seconds != null ? `${(r.duration_seconds as number).toFixed(2)}s` : "—"}</td>
                  <td className="px-4 py-3"><Badge variant="outline">{String(r.processing_status ?? "—")}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
