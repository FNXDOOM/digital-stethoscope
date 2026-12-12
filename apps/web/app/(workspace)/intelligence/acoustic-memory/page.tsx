"use client";
import { useState } from "react";
import { useAcousticMemoryStatus, useAcousticMemorySearch } from "@/lib/hooks";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { GitBranch, AlertCircle, Search, Database } from "lucide-react";

type SearchResult = {
  score: number;
  recording_id: string | null;
  dataset: string | null;
  canonical_label: string | null;
  sensor_modality: string | null;
  sampling_rate_hz: number | null;
  duration_s: number | null;
};

export default function AcousticMemoryPage() {
  const { data: status, isLoading: statusLoad } = useAcousticMemoryStatus();
  const [recordingId, setRecordingId] = useState("");
  const [datasetFilter, setDatasetFilter] = useState<string | undefined>();
  const [sensorFilter, setSensorFilter] = useState<string | undefined>();
  const [topK, setTopK] = useState(10);
  const [submittedId, setSubmittedId] = useState<string | null>(null);
  const [queryVec, setQueryVec] = useState<number[] | null>(null);
  const [fetchingVec, setFetchingVec] = useState(false);
  const [fetchError, setFetchError] = useState<string | null>(null);

  const { data: searchResult, isLoading: searching } = useAcousticMemorySearch(
    queryVec, topK, datasetFilter, sensorFilter,
  );

  const handleSearch = async () => {
    if (!recordingId.trim()) return;
    setFetchingVec(true);
    setFetchError(null);
    setQueryVec(null);
    try {
      const base = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
      const r = await fetch(`${base}/api/v1/signals/${recordingId.trim()}/features`);
      if (!r.ok) throw new Error(`${r.status}: ${r.statusText}`);
      const data = await r.json();
      if (!data.feature_vector || data.feature_vector.length !== 78)
        throw new Error("Expected 78-feature vector");
      setQueryVec(data.feature_vector);
      setSubmittedId(recordingId.trim());
    } catch (e) {
      setFetchError(e instanceof Error ? e.message : "Failed to fetch features");
    } finally {
      setFetchingVec(false);
    }
  };

  const labelColor = (l: string | null) => {
    if (l === "leak") return "#EF4444";
    if (l === "normal") return "#10B981";
    if (l === "environmental_noise") return "#F59E0B";
    return "#64748B";
  };

  return (
    <div className="space-y-5">
      <div>
        <div className="flex items-center gap-2 mb-1">
          <GitBranch className="h-4 w-4 text-[#22D3EE]" />
          <h1 className="text-lg font-semibold">Acoustic Memory</h1>
          {status && (
            <Badge variant="healthy">
              {status.points_count?.toLocaleString()} vectors · {status.vector_dim}D
            </Badge>
          )}
        </div>
        <p className="text-xs text-muted-foreground">
          Similarity search over {status?.points_count ?? "…"} indexed acoustic recordings ·
          Cosine distance in 78-feature space
        </p>
      </div>

      <div className="rounded-lg border border-[#F59E0B]/30 bg-[#F59E0B]/5 px-4 py-2.5 text-xs text-[#F59E0B] flex items-center gap-2">
        <AlertCircle className="h-3.5 w-3.5 shrink-0" />
        Similarity scores indicate proximity in acoustic feature space — not leak probability.
        Recordings from different sensors and environments are not directly comparable in amplitude.
      </div>

      {/* Query panel */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">Query by Recording ID</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          <div className="flex gap-2">
            <Input
              placeholder="e.g. upload_48b17f45f316"
              value={recordingId}
              onChange={e => setRecordingId(e.target.value)}
              className="bg-secondary border-border font-mono text-xs"
              onKeyDown={e => e.key === "Enter" && handleSearch()}
            />
            <Button variant="cyan" onClick={handleSearch} disabled={fetchingVec || !recordingId.trim()}>
              {fetchingVec ? "Loading…" : <><Search className="h-4 w-4 mr-1" />Search</>}
            </Button>
          </div>

          <div className="flex gap-3 flex-wrap">
            <Select value={datasetFilter} onValueChange={v => setDatasetFilter(v === "all" ? undefined : v)}>
              <SelectTrigger className="w-40 h-7 text-xs bg-secondary border-border">
                <SelectValue placeholder="All datasets" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All datasets</SelectItem>
                <SelectItem value="dongguan">Dongguan</SelectItem>
                <SelectItem value="hong_kong">Hong Kong</SelectItem>
                <SelectItem value="experimental_testbed">Testbed</SelectItem>
              </SelectContent>
            </Select>

            <Select value={sensorFilter} onValueChange={v => setSensorFilter(v === "all" ? undefined : v)}>
              <SelectTrigger className="w-44 h-7 text-xs bg-secondary border-border">
                <SelectValue placeholder="All sensors" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All sensors</SelectItem>
                <SelectItem value="noise_logger">Noise logger</SelectItem>
                <SelectItem value="hydrophone">Hydrophone</SelectItem>
              </SelectContent>
            </Select>

            <Select value={String(topK)} onValueChange={v => setTopK(Number(v))}>
              <SelectTrigger className="w-24 h-7 text-xs bg-secondary border-border">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {[5, 10, 20].map(k => <SelectItem key={k} value={String(k)}>Top {k}</SelectItem>)}
              </SelectContent>
            </Select>
          </div>

          {fetchError && <p className="text-xs text-[#EF4444]">Error: {fetchError}</p>}
        </CardContent>
      </Card>

      {/* Results */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground">
            {submittedId
              ? `Similar recordings to ${submittedId}`
              : "Similar Recordings"}
          </CardTitle>
        </CardHeader>
        <CardContent>
          {searching ? (
            <LoadingSkeleton rows={5} />
          ) : !searchResult ? (
            <EmptyState
              icon={GitBranch}
              title="No query submitted"
              description="Enter a recording ID and press Search to retrieve similar recordings."
              className="py-12"
            />
          ) : searchResult.error ? (
            <ErrorState title="Search failed" description={searchResult.error} />
          ) : (
            <div className="space-y-2">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-border">
                    {["Rank", "Score", "Recording ID", "Dataset", "Label", "Sensor", "SR (Hz)", "Dur (s)"].map(h => (
                      <th key={h} className="pb-2 text-left font-medium text-muted-foreground">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {(searchResult.results as SearchResult[]).map((r, i) => (
                    <tr key={r.recording_id ?? i} className="hover:bg-secondary/30">
                      <td className="py-2 font-mono text-muted-foreground">{i + 1}</td>
                      <td className="py-2 font-mono font-semibold text-[#22D3EE]">{r.score.toFixed(4)}</td>
                      <td className="py-2 font-mono text-[11px] max-w-[120px] truncate">{r.recording_id ?? "—"}</td>
                      <td className="py-2 capitalize">{r.dataset?.replace(/_/g, " ") ?? "—"}</td>
                      <td className="py-2">
                        <span className="font-semibold" style={{ color: labelColor(r.canonical_label) }}>
                          {r.canonical_label ?? "—"}
                        </span>
                      </td>
                      <td className="py-2 text-muted-foreground">{r.sensor_modality?.replace(/_/g, " ") ?? "—"}</td>
                      <td className="py-2 font-mono">{r.sampling_rate_hz?.toLocaleString() ?? "—"}</td>
                      <td className="py-2 font-mono">{r.duration_s?.toFixed(1) ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <p className="text-[10px] text-muted-foreground mt-2">{searchResult.note}</p>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
