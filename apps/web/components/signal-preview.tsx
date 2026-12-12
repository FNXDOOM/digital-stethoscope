import { useId } from "react";
import type { WaveformResponse } from "@/lib/api";

export function SignalPreview({ waveform }: { waveform?: WaveformResponse }) {
  const grid = useId();
  const samples = waveform?.samples ?? [];
  const times = waveform?.times_s ?? [];
  const start = times[0] ?? 0;
  const end = times[times.length - 1] ?? 0;
  const duration = end - start;
  const peak = samples.reduce((max, value) => Math.max(max, Math.abs(value)), 0) || 1;
  const points = samples.map((sample, index) => {
    const x = duration > 0 ? ((times[index] - start) / duration) * 720 : 0;
    return `${x.toFixed(2)},${(64 - (sample / peak) * 50).toFixed(2)}`;
  }).join(" ");

  return (
    <figure className="min-w-0">
      <svg
        role={samples.length ? "img" : undefined}
        aria-label={samples.length ? "Recorded amplitude over time, scaled to the largest absolute sample" : undefined}
        aria-hidden={samples.length ? undefined : true}
        viewBox="0 0 720 128"
        preserveAspectRatio="none"
        className="block h-24 w-full sm:h-32"
      >
        <defs>
          <pattern id={grid} width="60" height="32" patternUnits="userSpaceOnUse">
            <path d="M 60 0 H 0 V 32" fill="none" stroke="var(--instrument-line)" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="720" height="128" fill={`url(#${grid})`} />
        <path d="M0 64H720" fill="none" stroke="var(--instrument-muted)" strokeWidth="0.8" strokeDasharray="4 6" />
        {samples.length > 0 && (
          <polyline points={points} fill="none" stroke="var(--signal)" strokeWidth="1.4" vectorEffect="non-scaling-stroke" />
        )}
      </svg>
      <figcaption className="mt-2 flex justify-between gap-2 font-mono text-[10px] text-[var(--instrument-muted)]">
        {samples.length ? <><span>{start.toFixed(2)} s</span><span>Time (s)</span><span>{end.toFixed(2)} s</span></> : <span>Time (s) · no samples plotted</span>}
      </figcaption>
    </figure>
  );
}
