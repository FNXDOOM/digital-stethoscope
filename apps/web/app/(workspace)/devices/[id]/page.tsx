"use client";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { qk } from "@/lib/query-keys";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { LoadingSkeleton } from "@/components/feedback/loading-skeleton";
import { ErrorState } from "@/components/feedback/error-state";
import { EmptyState } from "@/components/feedback/empty-state";
import { Wifi, ArrowLeft, Activity } from "lucide-react";
import Link from "next/link";

const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export default function DeviceDetailPage() {
  const { id } = useParams<{ id: string }>();

  const { data: device, isLoading, isError } = useQuery({
    queryKey: qk.device(id),
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/devices/${id}`);
      if (!r.ok) throw new Error(`${r.status}`);
      return r.json();
    },
    enabled: !!id,
  });

  const { data: telemetry } = useQuery({
    queryKey: ["devices", id, "telemetry"],
    queryFn: async () => {
      const r = await fetch(`${BASE}/api/v1/devices/${id}/telemetry?limit=50`);
      if (!r.ok) return { items: [] };
      return r.json();
    },
    enabled: !!id,
    refetchInterval: 15_000,
  });

  if (isLoading) return <LoadingSkeleton rows={5} />;
  if (isError || !device) return <ErrorState title="Device not found" description={`ID: ${id}`} />;

  const d = device as Record<string, unknown>;
  const tItems = (telemetry?.items ?? []) as Array<Record<string, unknown>>;
  const status = String(d.status ?? "unknown");

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-3">
        <Link href="/devices"><Button variant="ghost" size="sm"><ArrowLeft className="h-4 w-4 mr-1" /> Back</Button></Link>
        <div>
          <div className="flex items-center gap-2">
            <Wifi className="h-4 w-4 text-[#22D3EE]" />
            <h1 className="text-lg font-semibold">{String(d.device_name ?? d.device_serial ?? "Device")}</h1>
            <Badge variant={status === "online" ? "healthy" : status === "degraded" ? "warning" : status === "offline" ? "critical" : "outline"}>
              {status}
            </Badge>
          </div>
          <p className="text-xs text-muted-foreground">
            Serial: <span className="font-mono">{String(d.device_serial ?? "—")}</span> ·
            Sensor: {String(d.sensor_modality ?? "—").replace(/_/g, " ")}
          </p>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="bg-card border-border">
          <CardHeader className="pb-2"><CardTitle className="text-xs text-muted-foreground">Device Configuration</CardTitle></CardHeader>
          <CardContent className="grid grid-cols-2 gap-x-4 gap-y-2 text-xs">
            {([
              ["Hardware model", String(d.hardware_model ?? "—")],
              ["Firmware", String(d.firmware_version ?? "—")],
              ["Nominal SR", d.nominal_sampling_rate_hz ? `${d.nominal_sampling_rate_hz} Hz` : "—"],
              ["Effective SR", d.effective_sampling_rate_hz ? `${d.effective_sampling_rate_hz} Hz` : "—"],
              ["Last heartbeat", d.last_heartbeat_at ? new Date(String(d.last_heartbeat_at)).toLocaleString() : "—"],
              ["Signal quality", d.last_signal_quality != null ? (d.last_signal_quality as number).toFixed(2) : "—"],
              ["MQTT topic prefix", String(d.mqtt_topic_prefix ?? "—")],
            ] as [string, string][]).map(([k, v]) => (
              <div key={k}><span className="text-muted-foreground">{k}:</span> <span className="font-mono">{v}</span></div>
            ))}
          </CardContent>
        </Card>

        <Card className="bg-card border-border">
          <CardHeader className="pb-2 flex flex-row items-center justify-between">
            <CardTitle className="text-xs text-muted-foreground">Recent Telemetry ({tItems.length})</CardTitle>
            <Activity className="h-3.5 w-3.5 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            {tItems.length === 0 ? (
              <EmptyState icon={Activity} title="No telemetry" description="No messages received yet." className="py-8" />
            ) : (
              <div className="space-y-1 max-h-48 overflow-y-auto">
                {tItems.map((t, i) => (
                  <div key={i} className="flex items-center justify-between text-xs py-1 border-b border-border last:border-0">
                    <span className="text-muted-foreground">
                      {t.received_at ? new Date(String(t.received_at)).toLocaleTimeString() : "—"}
                    </span>
                    <span className="font-mono capitalize">{String(t.source ?? "mqtt")}</span>
                    {t.signal_quality != null && (
                      <span className="font-mono">{(t.signal_quality as number).toFixed(2)}</span>
                    )}
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
