"use client";
import { useState } from "react";
import {
  useDevices, useMqttHealth, useMqttReplayStatus, useMqttReplayMutation,
  useRegisterDevice, usePipelines,
} from "@/lib/hooks";
import { SeverityBadge } from "@/components/severity-badge";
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
import {
  Wifi, WifiOff, AlertTriangle, HelpCircle, Radio,
  Play, Square, RefreshCw, AlertCircle, Plus, ChevronRight,
} from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";

function DeviceStatusIcon({ status }: { status: string }) {
  if (status === "online") return <Wifi className="h-4 w-4 text-[#10B981]" />;
  if (status === "degraded") return <AlertTriangle className="h-4 w-4 text-[#F59E0B]" />;
  if (status === "offline") return <WifiOff className="h-4 w-4 text-[#EF4444]" />;
  if (status === "replay") return <Radio className="h-4 w-4 text-[#22D3EE]" />;
  return <HelpCircle className="h-4 w-4 text-[#64748B]" />;
}

export default function DevicesPage() {
  const { data: devicesData, isLoading, isError, refetch } = useDevices();
  const { data: pipelinesData } = usePipelines();
  const { data: mqttHealth } = useMqttHealth();
  const { data: replayStatus, refetch: refetchReplay } = useMqttReplayStatus();
  const replayMutation = useMqttReplayMutation();
  const registerDevice = useRegisterDevice();

  const [nDevices, setNDevices] = useState("2");
  const [speed, setSpeed] = useState("10");
  const [recs, setRecs] = useState("3");

  const [regOpen, setRegOpen] = useState(false);
  const [serial, setSerial] = useState("");
  const [devName, setDevName] = useState("");
  const [modality, setModality] = useState("noise_logger");
  const [sampleRate, setSampleRate] = useState("8000");
  const [segmentId, setSegmentId] = useState("none");

  const devices = devicesData?.items ?? [];
  const segments = ((pipelinesData?.items ?? []) as Array<Record<string, unknown>>).flatMap((p) =>
    Array.isArray(p.segments) ? (p.segments as Array<Record<string, unknown>>) : []
  );
  const isReplaying = replayStatus?.running === true;

  const handleReplay = async () => {
    if (isReplaying) {
      await replayMutation.mutateAsync({ action: "stop" });
    } else {
      await replayMutation.mutateAsync({
        action: "start",
        n_devices: parseInt(nDevices) || 2,
        speed: parseFloat(speed) || 10,
        per_device_recordings: parseInt(recs) || 3,
        seed: 42,
      });
    }
    refetchReplay();
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!serial.trim()) return;
    try {
      await registerDevice.mutateAsync({
        device_serial: serial.trim(),
        device_name: devName.trim() || `Sensor ${serial.trim()}`,
        sensor_modality: modality,
        nominal_sampling_rate_hz: parseInt(sampleRate) || 8000,
        segment_id: segmentId !== "none" ? segmentId : undefined,
      });
      toast.success(`Device "${serial}" registered`);
      setRegOpen(false);
      setSerial("");
      setDevName("");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to register device");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Wifi className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">Device Management</h1>
          </div>
          <p className="text-xs text-muted-foreground">
            {devicesData?.total ?? 0} registered devices · MQTT: {mqttHealth?.mqtt?.connected ? "connected" : "disconnected"}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="cyan" size="sm" onClick={() => setRegOpen(true)}>
            <Plus className="h-3.5 w-3.5 mr-1" /> Register Device
          </Button>
          <Button variant="outline" size="sm" onClick={() => refetch()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {/* MQTT Replay Control */}
      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs text-muted-foreground flex items-center gap-1.5">
            <Radio className="h-3.5 w-3.5" />
            Dataset Replay Streamer
            {isReplaying && <Badge variant="healthy" className="text-[10px] animate-pulse">STREAMING</Badge>}
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="rounded border border-[#22D3EE]/30 bg-[#22D3EE]/5 px-3 py-2 text-xs text-[#22D3EE] flex items-center gap-2">
            <AlertCircle className="h-3.5 w-3.5 shrink-0" />
            <span>
              <strong>DATASET REPLAY STREAM</strong> — Streams real Dongguan/HK acoustic windows over Mosquitto MQTT
              (<code className="mx-1 bg-[#22D3EE]/10 px-1 rounded">operating_mode=dataset_replay</code>)
              through the live DSP, ML inference, severity scoring, and alerting pipeline.
            </span>
          </div>

          {!isReplaying && (
            <div className="grid grid-cols-3 gap-3 max-w-sm">
              <div>
                <Label className="text-xs text-muted-foreground">Virtual devices</Label>
                <Input value={nDevices} onChange={e => setNDevices(e.target.value)}
                  className="mt-1 h-7 text-xs bg-secondary border-border" type="number" min="1" max="10" />
              </div>
              <div>
                <Label className="text-xs text-muted-foreground">Speed</Label>
                <Input value={speed} onChange={e => setSpeed(e.target.value)}
                  className="mt-1 h-7 text-xs bg-secondary border-border" type="number" min="1" max="100" />
              </div>
              <div>
                <Label className="text-xs text-muted-foreground">Recs/device</Label>
                <Input value={recs} onChange={e => setRecs(e.target.value)}
                  className="mt-1 h-7 text-xs bg-secondary border-border" type="number" min="1" max="20" />
              </div>
            </div>
          )}

          <div className="flex items-center gap-3">
            <Button
              variant={isReplaying ? "destructive" : "cyan"}
              size="sm"
              onClick={handleReplay}
              disabled={replayMutation.isPending}
            >
              {isReplaying ? (
                <><Square className="h-3.5 w-3.5 mr-1.5" />Stop Replay</>
              ) : (
                <><Play className="h-3.5 w-3.5 mr-1.5" />Start Replay</>
              )}
            </Button>
            {replayMutation.isError && (
              <span className="text-xs text-[#EF4444]">
                {(replayMutation.error as Error).message}
              </span>
            )}
          </div>

          {isReplaying && replayStatus?.stats && (
            <div className="grid grid-cols-4 gap-3 text-xs">
              {[
                ["Published", replayStatus.stats.published],
                ["Devices", replayStatus.stats.devices],
                ["Duplicated", replayStatus.stats.duplicated],
                ["Dropped", replayStatus.stats.dropped],
              ].map(([k, v]) => (
                <div key={String(k)} className="bg-secondary rounded p-2 text-center">
                  <p className="text-muted-foreground">{k}</p>
                  <p className="font-mono font-semibold text-[#22D3EE]">{String(v)}</p>
                </div>
              ))}
            </div>
          )}

          {/* Ingestion stats */}
          {mqttHealth && (
            <div className="grid grid-cols-3 gap-3 text-xs border-t border-border pt-3">
              {[
                ["MQTT received", mqttHealth.received ?? 0],
                ["Processed", mqttHealth.processed ?? 0],
                ["Queue depth", mqttHealth.queue_depth ?? 0],
              ].map(([k, v]) => (
                <div key={String(k)}>
                  <span className="text-muted-foreground">{k}:</span>{" "}
                  <span className="font-mono">{String(v)}</span>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Device list */}
      {isLoading ? <LoadingSkeleton rows={4} /> : isError ? (
        <ErrorState title="Devices unavailable" description="Cannot load device list." onRetry={() => refetch()} />
      ) : devices.length === 0 ? (
        <EmptyState
          icon={Wifi}
          title="No devices registered"
          description="Register physical or virtual devices, or start dataset replay to stream sensor data."
        />
      ) : (
        <div className="rounded-lg border border-border overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-secondary">
              <tr>
                {["", "Serial / Name", "Segment", "Sensor", "Status", "Latest Severity", "Quality", "Last Heartbeat", "SR (Hz)", ""].map(h => (
                  <th key={h} className="px-3 py-2.5 text-left font-medium text-muted-foreground whitespace-nowrap">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {devices.map((d) => {
                const rec = d as Record<string, unknown>;
                const status = String(rec.derived_status ?? rec.status ?? "unknown");
                return (
                  <tr key={String(rec.id)} className="bg-card hover:bg-secondary/50">
                    <td className="px-3 py-3"><DeviceStatusIcon status={status} /></td>
                    <td className="px-3 py-3">
                      <p className="font-mono font-medium">{String(rec.device_serial ?? "—")}</p>
                      <p className="text-[10px] text-muted-foreground">{String(rec.device_name ?? "")}</p>
                    </td>
                    <td className="px-3 py-3 text-muted-foreground">
                      {rec.segment_name ? String(rec.segment_name) : <span className="opacity-50">Unassigned</span>}
                    </td>
                    <td className="px-3 py-3 text-muted-foreground capitalize">
                      {String(rec.sensor_modality ?? "—").replace(/_/g, " ")}
                    </td>
                    <td className="px-3 py-3">
                      <Badge variant={
                        status === "online" ? "healthy" :
                        status === "degraded" ? "warning" :
                        status === "offline" ? "critical" : "outline"
                      }>{status}</Badge>
                    </td>
                    <td className="px-3 py-3">
                      {rec.latest_severity ? (
                        <SeverityBadge level={String(rec.latest_severity)} />
                      ) : (
                        <span className="text-muted-foreground">—</span>
                      )}
                    </td>
                    <td className="px-3 py-3 font-mono">
                      {rec.last_signal_quality != null ? `${(Number(rec.last_signal_quality) * 100).toFixed(0)}%` : "—"}
                    </td>
                    <td className="px-3 py-3 text-muted-foreground whitespace-nowrap">
                      {rec.last_heartbeat_at
                        ? new Date(String(rec.last_heartbeat_at)).toLocaleString()
                        : "—"}
                    </td>
                    <td className="px-3 py-3 font-mono">
                      {String(rec.nominal_sampling_rate_hz ?? "—")}
                    </td>
                    <td className="px-3 py-3">
                      <Link href={`/devices/${String(rec.id)}`}>
                        <Button variant="ghost" size="icon" className="h-7 w-7">
                          <ChevronRight className="h-4 w-4" />
                        </Button>
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      {/* Register Device Modal */}
      <Dialog open={regOpen} onOpenChange={setRegOpen}>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="text-sm">Register Acoustic Sensor Device</DialogTitle>
          </DialogHeader>
          <form onSubmit={handleRegister} className="space-y-3 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Device Serial</Label>
                <Input value={serial} onChange={(e) => setSerial(e.target.value)} placeholder="ds2-node-01" required className="mt-1" />
              </div>
              <div>
                <Label className="text-xs">Display Name</Label>
                <Input value={devName} onChange={(e) => setDevName(e.target.value)} placeholder="Sector A Logger" className="mt-1" />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label className="text-xs">Sensor Modality</Label>
                <Select value={modality} onValueChange={setModality}>
                  <SelectTrigger className="mt-1 h-8 text-xs"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="noise_logger">Noise Logger</SelectItem>
                    <SelectItem value="hydrophone">Hydrophone</SelectItem>
                    <SelectItem value="accelerometer">Accelerometer</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div>
                <Label className="text-xs">Sampling Rate (Hz)</Label>
                <Input type="number" value={sampleRate} onChange={(e) => setSampleRate(e.target.value)} className="mt-1 h-8 text-xs" />
              </div>
            </div>
            <div>
              <Label className="text-xs">Pipeline Segment (optional)</Label>
              <Select value={segmentId} onValueChange={setSegmentId}>
                <SelectTrigger className="mt-1 h-8 text-xs"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="none">Unassigned</SelectItem>
                  {segments.map((s) => (
                    <SelectItem key={String(s.id)} value={String(s.id)}>{String(s.name)}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" size="sm" onClick={() => setRegOpen(false)}>Cancel</Button>
              <Button type="submit" variant="cyan" size="sm" disabled={registerDevice.isPending}>Register</Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
