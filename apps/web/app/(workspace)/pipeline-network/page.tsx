"use client";
import { useEffect, useMemo, useState } from "react";
import ReactFlow, {
  Background, Controls, MiniMap, Handle, Position,
  useNodesState, useEdgesState,
  type Node, type Edge, type NodeProps,
} from "reactflow";
import "reactflow/dist/style.css";
import {
  usePipelines, useCreatePipeline, useSavePipelineTopology,
  useBootstrapPipeline, useDevices, useUpdateDevice, useReadings,
} from "@/lib/hooks";
import { api } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { SeverityBadge, SeverityScoreBar } from "@/components/severity-badge";
import {
  Network, RefreshCw, Plus, Save, Cpu, AlertTriangle, Gauge, Activity, GitBranch,
} from "lucide-react";
import { toast } from "sonner";
import { useQueryClient } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import Link from "next/link";

interface SegmentRecord {
  id: string;
  name: string;
  segment_index: number;
  material?: string;
  diameter_mm?: number;
  length_m?: number;
  condition?: string;
  severity_level?: string;
  severity_score?: number;
  open_incidents?: number;
  last_reading_at?: string | null;
  devices?: Array<{
    id: string;
    device_serial: string;
    device_name?: string;
    sensor_modality?: string;
    derived_status?: string;
    last_signal_quality?: number | null;
  }>;
}

interface PipelineRecord {
  id: string;
  name: string;
  description?: string;
  material?: string;
  diameter_mm?: number;
  length_m?: number;
  operating_pressure_bar?: number;
  status: string;
  overall_severity?: string;
  open_incidents?: number;
  n_segments: number;
  segments: SegmentRecord[];
  topology?: { nodes?: Node[]; edges?: Edge[] };
}

function JunctionNode({ data }: NodeProps) {
  return (
    <div className="rounded-lg border border-[#243247] bg-[#0F172A] px-3.5 py-2.5 shadow-md min-w-[140px]">
      <Handle type="target" position={Position.Left} className="!bg-[#22D3EE]" />
      <div className="flex items-center gap-2">
        <span className="h-2 w-2 rounded-full bg-[#22D3EE]" />
        <span className="text-xs font-semibold text-white">{String(data.label ?? "Node")}</span>
      </div>
      <p className="text-[10px] text-slate-400 mt-0.5 capitalize">{String(data.kind ?? "junction").replace(/_/g, " ")}</p>
      <Handle type="source" position={Position.Right} className="!bg-[#22D3EE]" />
    </div>
  );
}

function SegmentNode({ data, selected }: NodeProps) {
  const seg = data.segment as SegmentRecord | undefined;
  const sev = (seg?.severity_level ?? "normal").toLowerCase();
  const score = seg?.severity_score ?? 0;
  const borderClass =
    sev === "critical" ? "border-[#EF4444] shadow-[0_0_16px_rgba(239,68,68,0.35)]" :
    sev === "high"     ? "border-[#F97316] shadow-[0_0_12px_rgba(249,115,22,0.25)]" :
    sev === "medium"   ? "border-[#F59E0B]" :
    selected           ? "border-[#22D3EE]" : "border-[#243247]";

  return (
    <div className={`rounded-lg border-2 bg-[#101827] px-3.5 py-2.5 min-w-[210px] transition-all ${borderClass}`}>
      <Handle type="target" position={Position.Left} className="!bg-[#22D3EE]" />
      <div className="flex items-center justify-between gap-2 mb-1">
        <span className="text-xs font-semibold text-white truncate max-w-[130px]">
          {seg?.name ?? String(data.label ?? "Segment")}
        </span>
        <SeverityBadge level={sev} />
      </div>
      <div className="text-[10px] text-slate-400 flex items-center justify-between gap-2 mb-1.5">
        <span className="capitalize">{(seg?.material ?? data.material ?? "—").replace(/_/g, " ")}</span>
        <span className="font-mono">
          {seg?.diameter_mm ? `${seg.diameter_mm}mm` : ""}{seg?.length_m ? ` · ${seg.length_m}m` : ""}
        </span>
      </div>
      <SeverityScoreBar score={score} level={sev} className="mb-1.5" />
      <div className="flex items-center justify-between text-[10px] text-slate-400 border-t border-[#1E293B] pt-1">
        <span className="flex items-center gap-1">
          <Cpu className="h-3 w-3 text-[#22D3EE]" />
          {seg?.devices?.length ?? 0} sensor{(seg?.devices?.length ?? 0) === 1 ? "" : "s"}
        </span>
        {(seg?.open_incidents ?? 0) > 0 && (
          <span className="flex items-center gap-1 text-[#EF4444] font-semibold">
            <AlertTriangle className="h-3 w-3" /> {seg?.open_incidents} open
          </span>
        )}
      </div>
      <Handle type="source" position={Position.Right} className="!bg-[#22D3EE]" />
    </div>
  );
}

const NODE_TYPES = { junction: JunctionNode, segment: SegmentNode };

export default function PipelineNetworkPage() {
  const qc = useQueryClient();
  const { data, isLoading, isError, refetch } = usePipelines();
  const { data: devicesData } = useDevices();
  const createPipeline = useCreatePipeline();
  const saveTopology = useSavePipelineTopology();
  const bootstrap = useBootstrapPipeline();
  const updateDevice = useUpdateDevice();

  const pipelines = (data?.items ?? []) as unknown as PipelineRecord[];
  const allDevices = (devicesData?.items ?? []) as Array<Record<string, unknown>>;

  const [selectedPipelineId, setSelectedPipelineId] = useState<string | null>(null);
  const activePipeline = useMemo(
    () => pipelines.find((p) => p.id === selectedPipelineId) ?? pipelines[0] ?? null,
    [pipelines, selectedPipelineId]
  );

  const [selectedSegmentId, setSelectedSegmentId] = useState<string | null>(null);
  const activeSegment = useMemo(() => {
    if (!activePipeline) return null;
    return activePipeline.segments.find((s) => s.id === selectedSegmentId) ?? activePipeline.segments[0] ?? null;
  }, [activePipeline, selectedSegmentId]);

  const { data: segReadings } = useReadings({
    segment_id: activeSegment?.id,
    limit: 10,
  });

  const [nodes, setNodes, onNodesChange] = useNodesState([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState([]);

  // Sync ReactFlow nodes/edges with activePipeline + live segment severity
  useEffect(() => {
    if (!activePipeline) {
      setNodes([]);
      setEdges([]);
      return;
    }
    const rawNodes = activePipeline.topology?.nodes ?? [];
    const rawEdges = activePipeline.topology?.edges ?? [];
    const segById = new Map(activePipeline.segments.map((s) => [s.id, s]));

    const enrichedNodes: Node[] = rawNodes.map((n) => {
      const segId = (n.data as Record<string, unknown>)?.segment_id as string | undefined;
      const seg = segId ? segById.get(segId) : undefined;
      return {
        ...n,
        data: {
          ...(n.data ?? {}),
          segment: seg,
        },
      };
    });

    const enrichedEdges: Edge[] = rawEdges.map((e) => {
      const targetSegId = ((e.data as Record<string, unknown>)?.segment_id as string | undefined)
        ?? (e.target.startsWith("seg-") ? e.target.replace("seg-", "") : undefined);
      const seg = targetSegId ? segById.get(targetSegId) : undefined;
      const sev = seg?.severity_level ?? "normal";
      const stroke =
        sev === "critical" ? "#EF4444" :
        sev === "high"     ? "#F97316" :
        sev === "medium"   ? "#F59E0B" : "#22D3EE";
      return {
        ...e,
        animated: sev !== "normal" || Boolean(e.animated),
        style: { stroke, strokeWidth: sev === "critical" || sev === "high" ? 3 : 2 },
      };
    });

    setNodes(enrichedNodes);
    setEdges(enrichedEdges);
  }, [activePipeline, setNodes, setEdges]);

  // Create Pipeline Dialog state
  const [createOpen, setCreateOpen] = useState(false);
  const [pName, setPName] = useState("");
  const [pMaterial, setPMaterial] = useState("ductile_iron");
  const [pDiameter, setPDiameter] = useState("300");
  const [pLength, setPLength] = useState("1200");
  const [pSegments, setPSegments] = useState("Intake Header, Main Trunk, Distribution Branch");

  // Add Segment Dialog state
  const [segOpen, setSegOpen] = useState(false);
  const [segName, setSegName] = useState("");
  const [segLength, setSegLength] = useState("400");

  // Assign Device state
  const [assignDevId, setAssignDevId] = useState("");

  const handleSaveLayout = async () => {
    if (!activePipeline) return;
    try {
      const cleanNodes = nodes.map((n) => ({
        id: n.id,
        type: n.type,
        position: n.position,
        data: { ...n.data, segment: undefined },
      }));
      await saveTopology.mutateAsync({
        pipelineId: activePipeline.id,
        topology: { nodes: cleanNodes, edges },
      });
      toast.success("Pipeline topology layout saved");
    } catch {
      toast.error("Failed to save topology layout");
    }
  };

  const handleCreatePipeline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!pName.trim()) return;
    const segNames = pSegments.split(",").map((s) => s.trim()).filter(Boolean);
    const totalLen = parseFloat(pLength) || 1200;
    const diam = parseFloat(pDiameter) || 300;
    try {
      const res = await createPipeline.mutateAsync({
        name: pName.trim(),
        material: pMaterial,
        diameter_mm: diam,
        length_m: totalLen,
        segments: segNames.map((name) => ({
          name,
          material: pMaterial,
          diameter_mm: diam,
          length_m: Math.round(totalLen / Math.max(1, segNames.length)),
        })),
      });
      setSelectedPipelineId(String(res.id));
      setCreateOpen(false);
      setPName("");
      toast.success(`Pipeline "${pName}" created`);
    } catch {
      toast.error("Failed to create pipeline");
    }
  };

  const handleAddSegment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activePipeline || !segName.trim()) return;
    try {
      await api.addPipelineSegment(activePipeline.id, {
        name: segName.trim(),
        material: activePipeline.material,
        diameter_mm: activePipeline.diameter_mm,
        length_m: parseFloat(segLength) || 400,
      });
      qc.invalidateQueries({ queryKey: qk.pipelines() });
      setSegOpen(false);
      setSegName("");
      toast.success(`Segment "${segName}" added`);
    } catch {
      toast.error("Failed to add segment");
    }
  };

  const handleAssignDevice = async () => {
    if (!activeSegment || !assignDevId) return;
    try {
      await updateDevice.mutateAsync({
        deviceId: assignDevId,
        body: { segment_id: activeSegment.id },
      });
      setAssignDevId("");
      toast.success(`Sensor attached to ${activeSegment.name}`);
    } catch {
      toast.error("Failed to attach sensor");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Network className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Interactive Pipeline Network Twin</h1>
            {activePipeline && (
              <SeverityBadge level={activePipeline.overall_severity ?? "normal"} />
            )}
          </div>
          <p className="text-xs text-muted-foreground">
            {pipelines.length} pipeline{pipelines.length !== 1 ? "s" : ""} · Live acoustic severity overlay per segment and attached sensor
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          {pipelines.length > 1 && (
            <Select value={activePipeline?.id ?? ""} onValueChange={setSelectedPipelineId}>
              <SelectTrigger className="w-52 h-8 text-xs bg-secondary border-border">
                <SelectValue placeholder="Select pipeline" />
              </SelectTrigger>
              <SelectContent>
                {pipelines.map((p) => (
                  <SelectItem key={p.id} value={p.id} className="text-xs">{p.name}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          )}
          <Button variant="outline" size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-3.5 w-3.5 mr-1" /> New Pipeline
          </Button>
          {activePipeline && (
            <>
              <Button variant="outline" size="sm" onClick={() => setSegOpen(true)}>
                <GitBranch className="h-3.5 w-3.5 mr-1" /> Add Segment
              </Button>
              <Button variant="cyan" size="sm" onClick={handleSaveLayout} disabled={saveTopology.isPending}>
                <Save className="h-3.5 w-3.5 mr-1" /> Save Layout
              </Button>
            </>
          )}
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {isLoading ? <LoadingSkeleton rows={6} /> :
       isError ? <ErrorState title="Pipelines unavailable" description="Cannot load pipeline topology from database." onRetry={() => refetch()} /> :
       !activePipeline ? (
        <EmptyState
          icon={Network}
          title="No pipelines registered"
          description="Create a distribution pipeline or initialize a starter water distribution network."
          action={
            <div className="flex gap-2">
              <Button variant="cyan" size="sm" onClick={() => bootstrap.mutate()} disabled={bootstrap.isPending}>
                Initialize Network
              </Button>
              <Button variant="outline" size="sm" onClick={() => setCreateOpen(true)}>
                Create Custom Pipeline
              </Button>
            </div>
          }
        />
      ) : (
        <>
          {/* Pipeline Metadata Bar */}
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            {[
              ["Pipeline", activePipeline.name],
              ["Material", (activePipeline.material ?? "—").replace(/_/g, " ")],
              ["Diameter / Length", `${activePipeline.diameter_mm ?? "—"}mm · ${activePipeline.length_m ?? "—"}m`],
              ["Segments", String(activePipeline.n_segments)],
              ["Open Incidents", String(activePipeline.open_incidents ?? 0)],
            ].map(([k, v]) => (
              <Card key={k} className="bg-card border-border">
                <CardContent className="p-3">
                  <p className="text-[10px] text-muted-foreground uppercase">{k}</p>
                  <p className="text-xs font-semibold font-mono mt-0.5 truncate capitalize">{v}</p>
                </CardContent>
              </Card>
            ))}
          </div>

          {/* ReactFlow Canvas */}
          <Card className="bg-[#080D17] border-border overflow-hidden">
            <CardHeader className="py-2.5 px-4 border-b border-border flex flex-row items-center justify-between">
              <CardTitle className="text-xs text-muted-foreground">
                Topology Canvas — Drag nodes to arrange · Click any segment node to inspect live readings
              </CardTitle>
              <div className="flex items-center gap-3 text-[10px] text-muted-foreground">
                <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-[#10B981]" /> Normal</span>
                <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-[#F59E0B]" /> Medium</span>
                <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-[#F97316]" /> High</span>
                <span className="flex items-center gap-1"><span className="h-2 w-2 rounded-full bg-[#EF4444]" /> Critical</span>
              </div>
            </CardHeader>
            <div className="h-[420px] w-full">
              <ReactFlow
                nodes={nodes}
                edges={edges}
                nodeTypes={NODE_TYPES}
                onNodesChange={onNodesChange}
                onEdgesChange={onEdgesChange}
                onNodeClick={(_, node) => {
                  const segId = (node.data as Record<string, unknown>)?.segment_id as string | undefined;
                  if (segId) setSelectedSegmentId(segId);
                }}
                fitView
              >
                <Background color="#1E293B" gap={20} />
                <Controls />
                <MiniMap
                  nodeColor={(n) => {
                    const seg = (n.data as Record<string, unknown>)?.segment as SegmentRecord | undefined;
                    const s = seg?.severity_level;
                    if (s === "critical") return "#EF4444";
                    if (s === "high") return "#F97316";
                    if (s === "medium") return "#F59E0B";
                    return "#22D3EE";
                  }}
                  style={{ backgroundColor: "#0F172A" }}
                />
              </ReactFlow>
            </div>
          </Card>

          {/* Segment Inspector + Live Readings */}
          {activeSegment && (
            <div className="grid gap-4 lg:grid-cols-2">
              <Card className="bg-card border-border">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                      <Activity className="h-3.5 w-3.5 text-[#22D3EE]" />
                      Segment Inspector: <span className="text-foreground font-semibold">{activeSegment.name}</span>
                    </CardTitle>
                    <SeverityBadge level={activeSegment.severity_level} score={activeSegment.severity_score} />
                  </div>
                </CardHeader>
                <CardContent className="space-y-3 text-xs">
                  <div className="grid grid-cols-2 gap-2">
                    <div><span className="text-muted-foreground">Material:</span> <span className="capitalize">{(activeSegment.material ?? "—").replace(/_/g, " ")}</span></div>
                    <div><span className="text-muted-foreground">Diameter:</span> <span className="font-mono">{activeSegment.diameter_mm ?? "—"} mm</span></div>
                    <div><span className="text-muted-foreground">Length:</span> <span className="font-mono">{activeSegment.length_m ?? "—"} m</span></div>
                    <div><span className="text-muted-foreground">Condition:</span> <span className="capitalize">{(activeSegment.condition ?? "unknown").replace(/_/g, " ")}</span></div>
                  </div>

                  {/* Attached Sensors */}
                  <div className="border-t border-border pt-3 space-y-2">
                    <p className="font-medium text-muted-foreground">Attached Acoustic Sensors ({activeSegment.devices?.length ?? 0})</p>
                    {(activeSegment.devices ?? []).length === 0 ? (
                      <p className="text-muted-foreground">No sensors attached to this segment yet.</p>
                    ) : (
                      <div className="space-y-1.5">
                        {activeSegment.devices?.map((d) => (
                          <Link
                            key={d.id}
                            href={`/devices/${d.id}`}
                            className="flex items-center justify-between rounded border border-border px-2.5 py-1.5 hover:bg-secondary/50"
                          >
                            <span className="font-mono">{d.device_serial}</span>
                            <div className="flex items-center gap-2">
                              <span className="text-muted-foreground capitalize">{d.sensor_modality?.replace(/_/g, " ")}</span>
                              <Badge variant={d.derived_status === "online" ? "healthy" : "outline"}>{d.derived_status}</Badge>
                            </div>
                          </Link>
                        ))}
                      </div>
                    )}

                    {/* Attach Sensor */}
                    {allDevices.length > 0 && (
                      <div className="flex items-center gap-2 pt-2">
                        <Select value={assignDevId} onValueChange={setAssignDevId}>
                          <SelectTrigger className="h-7 text-xs bg-secondary border-border flex-1">
                            <SelectValue placeholder="Attach sensor to this segment…" />
                          </SelectTrigger>
                          <SelectContent>
                            {allDevices.map((d) => (
                              <SelectItem key={String(d.id)} value={String(d.id)} className="text-xs">
                                {String(d.device_serial)} ({String(d.sensor_modality)})
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <Button size="sm" variant="outline" disabled={!assignDevId || updateDevice.isPending} onClick={handleAssignDevice}>
                          Attach
                        </Button>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>

              <Card className="bg-card border-border">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between">
                    <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
                      <Gauge className="h-3.5 w-3.5 text-[#22D3EE]" /> Segment Acoustic Readings
                    </CardTitle>
                    <Link href="/readings" className="text-[11px] text-[#22D3EE] hover:underline">
                      All readings
                    </Link>
                  </div>
                </CardHeader>
                <CardContent>
                  {!segReadings?.items?.length ? (
                    <p className="text-xs text-muted-foreground py-6 text-center">
                      No readings recorded on sensors attached to this segment yet.
                    </p>
                  ) : (
                    <div className="space-y-2">
                      {segReadings.items.slice(0, 6).map((r) => (
                        <div key={r.recording_id} className="flex items-center justify-between text-xs border-b border-border pb-1.5 last:border-0">
                          <div>
                            <p className="font-mono text-[11px]">{r.device_serial ?? r.recording_id}</p>
                            <p className="text-[10px] text-muted-foreground">
                              {r.predicted_label?.toUpperCase() ?? "—"} · RMS {r.rms?.toFixed(3) ?? "—"}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <SeverityBadge level={r.severity_level} score={r.severity_score} />
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          )}
        </>
      )}

      {/* Create Pipeline Modal */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-sm">Create Distribution Pipeline</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleCreatePipeline} className="space-y-3 text-xs">
            <div>
              <Label className="text-xs">Pipeline Name</Label>
              <Input value={pName} onChange={(e) => setPName(e.target.value)} placeholder="East Sector Feeder" required className="mt-1" />
            </div>
            <div className="grid grid-cols-3 gap-2">
              <div>
                <Label className="text-xs">Material</Label>
                <Select value={pMaterial} onValueChange={setPMaterial}>
                  <SelectTrigger className="mt-1 h-8 text-xs"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="ductile_iron">Ductile Iron</SelectItem>
                    <SelectItem value="cast_iron">Cast Iron</SelectItem>
                    <SelectItem value="pvc">PVC</SelectItem>
                    <SelectItem value="hdpe">HDPE</SelectItem>
                    <SelectItem value="steel">Steel</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs">Diameter (mm)</Label>
                <Input type="number" value={pDiameter} onChange={(e) => setPDiameter(e.target.value)} className="mt-1 h-8 text-xs" />
              </div>
              <div>
                <Label className="text-xs">Length (m)</Label>
                <Input type="number" value={pLength} onChange={(e) => setPLength(e.target.value)} className="mt-1 h-8 text-xs" />
              </div>
            </div>
            <div>
              <Label className="text-xs">Segments (comma-separated)</Label>
              <Input value={pSegments} onChange={(e) => setPSegments(e.target.value)} className="mt-1 text-xs" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setCreateOpen(false)}>Cancel</Button>
              <Button type="submit" variant="cyan" size="sm" disabled={createPipeline.isPending}>Create Pipeline</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Add Segment Modal */}
      <Dialog open={segOpen} onOpenChange={setSegOpen}>
        <DialogContent className="sm:max-w-sm">
          <DialogHeader>
            <DialogTitle className="text-sm">Add Pipeline Segment</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleAddSegment} className="space-y-3 text-xs">
            <div>
              <Label className="text-xs">Segment Name</Label>
              <Input value={segName} onChange={(e) => setSegName(e.target.value)} placeholder="Sector C Lateral" required className="mt-1" />
            </div>
            <div>
              <Label className="text-xs">Length (m)</Label>
              <Input type="number" value={segLength} onChange={(e) => setSegLength(e.target.value)} className="mt-1" />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setSegOpen(false)}>Cancel</Button>
              <Button type="submit" variant="cyan" size="sm">Add Segment</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
