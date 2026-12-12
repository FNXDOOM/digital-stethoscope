"use client";
import { useDataSourceStore } from "@/stores/data-source";
import { useMqttReplayStatus } from "@/lib/hooks";
import { cn } from "@/lib/utils";

const labels: Record<string, { label: string; color: string; dot: string }> = {
  live: {
    label: "LIVE MONITORING",
    color: "bg-[#10B981]/20 text-[#10B981] border-[#10B981]/30",
    dot: "bg-[#10B981]",
  },
  replay: {
    label: "DATASET REPLAY",
    color: "bg-[#3B82F6]/20 text-[#3B82F6] border-[#3B82F6]/30",
    dot: "bg-[#3B82F6]",
  },
  demo: {
    label: "STANDBY",
    color: "bg-[#64748B]/20 text-[#94A3B8] border-[#64748B]/30",
    dot: "bg-[#94A3B8]",
  },
};

export function DataSourceIndicator() {
  const mode = useDataSourceStore((s) => s.mode);
  const connected = useDataSourceStore((s) => s.connected);
  const { data: replayStatus } = useMqttReplayStatus();

  const effectiveMode = replayStatus?.running ? "replay" : mode;
  const cfg = labels[effectiveMode] ?? labels.live;

  return (
    <span
      title={connected ? "WebSocket real-time stream connected" : "Connecting to live stream..."}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[10px] font-semibold tracking-wider uppercase",
        cfg.color
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          cfg.dot,
          (connected || replayStatus?.running) && "animate-pulse"
        )}
      />
      {cfg.label}
    </span>
  );
}
