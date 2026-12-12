"use client";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Settings, Radio, Wifi, ShieldCheck } from "lucide-react";
import { useDataSourceStore } from "@/stores/data-source";
import { useCurrentUser, useSystemHealth } from "@/lib/hooks";
import type { DataSourceMode } from "@/types";
import Link from "next/link";

export default function SettingsPage() {
  const { mode, setMode, connected } = useDataSourceStore();
  const { data: health } = useSystemHealth();
  const { data: user } = useCurrentUser();

  const modes: { value: DataSourceMode; label: string; desc: string }[] = [
    {
      value: "live",
      label: "Live Monitoring",
      desc: "Real-time telemetry, uploaded acoustic analyses, and live WebSocket alerts from PostgreSQL and MQTT.",
    },
    {
      value: "replay",
      label: "Dataset Replay",
      desc: "Actual recorded public-dataset acoustic signals streamed over Mosquitto MQTT with provenance metadata.",
    },
  ];

  return (
    <div className="space-y-5 max-w-2xl">
      <div>
        <div className="flex items-center gap-2 mb-1">
            <Settings className="h-4 w-4 text-primary" />
          <h1 className="text-lg font-semibold">Platform Settings</h1>
        </div>
        <p className="text-xs text-muted-foreground">
          Configure operational telemetry source, WebSocket connectivity, and operator session.
        </p>
      </div>

      <Card className="bg-card border-border">
        <CardHeader className="pb-2">
          <CardTitle className="text-xs flex items-center gap-1.5">
            <Radio className="h-3.5 w-3.5 text-primary" /> Operational Telemetry Mode
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {modes.map((m) => (
            <button
              key={m.value}
              onClick={() => setMode(m.value)}
              aria-pressed={mode === m.value}
              className={`w-full text-left rounded-lg border p-4 transition-colors ${
                mode === m.value
                  ? "border-primary bg-accent"
                  : "border-border bg-card hover:bg-secondary"
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm font-medium text-foreground">{m.label}</span>
                {mode === m.value && (
                  <span className="instrument-eyebrow text-primary">Active</span>
                )}
              </div>
              <p className="text-xs text-muted-foreground">{m.desc}</p>
            </button>
          ))}
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2">
        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs flex items-center gap-1.5">
              <Wifi className="h-3.5 w-3.5 text-[#10B981]" /> Real-Time Connections
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-muted-foreground">WebSocket stream</span>
              <Badge variant={connected ? "healthy" : "warning"}>{connected ? "Connected" : "Reconnecting"}</Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">API environment</span>
              <span className="font-mono">{health?.environment ?? "—"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">MQTT broker</span>
              <Badge variant={health?.services?.mqtt === "healthy" ? "healthy" : "warning"}>
                {health?.services?.mqtt ?? "unknown"}
              </Badge>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-card border-border">
          <CardHeader className="pb-2">
            <CardTitle className="text-xs flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-[#22D3EE]" /> Operator Session
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            {user ? (
              <>
                <p className="text-foreground font-medium">{user.display_name || user.email}</p>
                <p className="text-muted-foreground">{user.email}</p>
                <Badge variant="healthy">Authenticated JWT</Badge>
              </>
            ) : (
              <>
                <p className="text-muted-foreground">Not signed in. Sign in to create/update incidents and acknowledge alerts.</p>
                <Link href="/sign-in">
                  <Button variant="cyan" size="sm" className="mt-1">Sign in</Button>
                </Link>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
