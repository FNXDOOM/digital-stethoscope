"use client";
import { useQuery } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { Download, FileText, Image, Table } from "lucide-react";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

function typeIcon(t: string) {
  if (["png","svg","pdf"].includes(t)) return <Image className="h-3.5 w-3.5" />;
  if (["tex","csv","json"].includes(t)) return <Table className="h-3.5 w-3.5" />;
  return <FileText className="h-3.5 w-3.5" />;
}

export default function ResearchReportsPage() {
  const { data, isLoading, isError } = useQuery({
    queryKey: qk.researchArtifacts(),
    queryFn: () => api.researchArtifacts(),
    staleTime: 5 * 60_000,
  });

  if (isLoading) return <LoadingSkeleton rows={6} />;
  if (isError || !data) return <ErrorState title="Research artifacts unavailable" description="Backend not reachable." />;

  const items = data.items;
  const byType: Record<string, typeof items> = {};
  for (const item of items) {
    const t = item.type || "other";
    byType[t] = [...(byType[t] ?? []), item];
  }

  const download = (path: string) => {
    window.open(`${BASE}/api/v1/system/research/figures/${path}`, "_blank");
  };

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <FileText className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Research Reports & Evidence</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          {items.length} publication artifacts · Download ZIP for complete evidence package
        </p>
      </div>

      <div className="flex gap-3">
        <Button variant="cyan" size="sm" onClick={() => window.open(`${BASE}/api/v1/system/research/artifacts`, "_blank")}>
          <Download className="h-3.5 w-3.5 mr-1" /> Browse All Artifacts
        </Button>
      </div>

      {Object.entries(byType)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([type, typeItems]) => (
          <Card key={type} className="bg-card border-border">
            <CardHeader className="pb-2">
              <CardTitle className="text-xs text-muted-foreground capitalize flex items-center gap-1.5">
                {typeIcon(type)} {type.toUpperCase()} files ({typeItems.length})
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-1 gap-1 sm:grid-cols-2 lg:grid-cols-3">
                {typeItems.map((item) => (
                  <div
                    key={item.path}
                    className="flex items-center justify-between p-2 rounded bg-secondary/40 hover:bg-secondary text-xs gap-2"
                  >
                    <span className="font-mono truncate">{item.name}</span>
                    <span className="text-muted-foreground shrink-0">{Math.round(item.size_bytes / 1024)}KB</span>
                    {["svg","png","pdf"].includes(type) && (
                      <Button
                        variant="ghost"
                        size="icon"
                        className="h-6 w-6 shrink-0"
                        onClick={() => window.open(`${BASE}/api/v1/system/research/figures/${item.name.replace(/\.[^.]+$/, "")}`, "_blank")}
                      >
                        <Download className="h-3 w-3" />
                      </Button>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        ))}
    </div>
  );
}
