"use client";
import { useEffect, useState } from "react";
import { useDataSourceStore } from "@/stores/data-source";
import { useMqttReplayStatus } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const labels: Record<string, { label: string; color: string; dot: string }> = {
  live: {
    label: "LIVE MONITORING",
    color: "bg-accent text-primary border-primary/20",
    dot: "bg-primary",
  },
  replay: {
    label: "DATASET REPLAY",
    color: "bg-chart-2/10 text-chart-2 border-chart-2/30",
    dot: "bg-chart-2",
  },
  demo: {
    label: "STANDBY",
    color: "bg-secondary text-muted-foreground border-border",
    dot: "bg-muted-foreground",
  },
};

export function DataSourceIndicator() {
  const mode = useDataSourceStore((s) => s.mode);
  const connected = useDataSourceStore((s) => s.connected);
  const { data: replayStatus } = useMqttReplayStatus();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  const effectiveMode = replayStatus?.running ? "replay" : !mounted || (mode === "live" && !connected) ? "demo" : mode;
  const cfg = labels[effectiveMode] ?? labels.live;

  return (
    <span
      title={mounted && connected ? "WebSocket real-time stream connected" : "Connecting to live stream…"}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-semibold tracking-wider uppercase",
        cfg.color
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          cfg.dot
        )}
      />
      {cfg.label}
    </span>
  );
}
