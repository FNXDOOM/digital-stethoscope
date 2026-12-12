"use client";
import { useEffect, useRef } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { useDataSourceStore } from "@/stores/data-source";
import { qk } from "@/lib/query-keys";
import { toast } from "sonner";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL ?? "ws://127.0.0.1:8000/api/v1/ws";

export function useLiveStream() {
  const qc = useQueryClient();
  const setConnected = useDataSourceStore((s) => s.setConnected);
  const setMode = useDataSourceStore((s) => s.setMode);
  const wsRef = useRef<WebSocket | null>(null);
  const retryRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    let disposed = false;

    function connect() {
      if (disposed) return;
      try {
        const ws = new WebSocket(WS_URL);
        wsRef.current = ws;

        ws.onopen = () => {
          setConnected(true);
          ws.send(JSON.stringify({ type: "subscribe", events: ["processing.completed"] }));
        };

        ws.onmessage = (ev) => {
          try {
            const msg = JSON.parse(ev.data);
            if (msg.type === "processing.completed") {
              if (msg.operating_mode === "dataset_replay") {
                setMode("replay");
              } else if (msg.operating_mode === "physical") {
                setMode("live");
              }

              qc.invalidateQueries({ queryKey: ["readings"] });
              qc.invalidateQueries({ queryKey: qk.metrics() });
              qc.invalidateQueries({ queryKey: ["incidents"] });
              qc.invalidateQueries({ queryKey: ["alerts"] });
              qc.invalidateQueries({ queryKey: qk.devices() });
              qc.invalidateQueries({ queryKey: qk.pipelines() });

              const sev = msg.severity?.severity_level;
              if (sev === "critical" || sev === "high") {
                toast.error(
                  `${String(sev).toUpperCase()} acoustic leak on ${msg.device_id ?? "sensor"}`,
                  {
                    description: `Severity score ${msg.severity?.severity_score ?? "—"}/100 · Recording ${msg.recording_id ?? ""}`,
                  }
                );
              }
            }
          } catch {
            // ignore non-json frames
          }
        };

        ws.onclose = () => {
          setConnected(false);
          if (!disposed) {
            retryRef.current = setTimeout(connect, 5000);
          }
        };

        ws.onerror = () => {
          ws.close();
        };
      } catch {
        setConnected(false);
        if (!disposed) {
          retryRef.current = setTimeout(connect, 5000);
        }
      }
    }

    connect();

    return () => {
      disposed = true;
      if (retryRef.current) clearTimeout(retryRef.current);
      wsRef.current?.close();
    };
  }, [qc, setConnected, setMode]);
}
