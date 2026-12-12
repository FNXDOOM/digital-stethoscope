"use client";
import ReactECharts from "echarts-for-react";
import type { EChartsOption } from "echarts";

interface StatChartProps {
  type: "line" | "bar";
  data: { labels: string[]; values: number[] };
  color?: string;
  height?: number;
  smooth?: boolean;
}

export function StatChart({
  type, data, color = "#22D3EE", height = 60, smooth = true
}: StatChartProps) {
  const option: EChartsOption = {
    grid: { top: 2, bottom: 2, left: 2, right: 2 },
    xAxis: { type: "category", data: data.labels, show: false },
    yAxis: { type: "value", show: false },
    series: [{
      type,
      data: data.values,
      smooth,
      symbol: "none",
      lineStyle: { color, width: 1.5 },
      areaStyle: type === "line" ? {
        color: { type: "linear", x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [{ offset: 0, color: `${color}30` }, { offset: 1, color: `${color}00` }]
        }
      } : undefined,
      itemStyle: { color },
      barMaxWidth: 4,
    }],
    tooltip: { trigger: "axis", confine: true,
      backgroundColor: "#172235", borderColor: "#243247", textStyle: { color: "#F1F5F9", fontSize: 11 }
    },
  };
  return <ReactECharts option={option} style={{ height, width: "100%" }} opts={{ renderer: "svg" }} />;
}

interface DonutChartProps {
  data: { name: string; value: number; color: string }[];
  height?: number;
}

export function DonutChart({ data, height = 160 }: DonutChartProps) {
  const option: EChartsOption = {
    tooltip: {
      trigger: "item",
      backgroundColor: "#172235", borderColor: "#243247",
      textStyle: { color: "#F1F5F9", fontSize: 11 },
      formatter: "{b}: {c} ({d}%)"
    },
    legend: { show: false },
    series: [{
      type: "pie",
      radius: ["50%", "75%"],
      center: ["50%", "50%"],
      data: data.map(d => ({ name: d.name, value: d.value, itemStyle: { color: d.color } })),
      label: { show: false },
      emphasis: { itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: "rgba(0,0,0,0.5)" } }
    }]
  };
  return <ReactECharts option={option} style={{ height, width: "100%" }} opts={{ renderer: "svg" }} />;
}

interface BarChartHorizontalProps {
  data: { label: string; value: number; color?: string }[];
  height?: number;
  maxValue?: number;
}

export function BarChartHorizontal({ data, height = 180, maxValue }: BarChartHorizontalProps) {
  const max = maxValue ?? Math.max(...data.map(d => d.value)) * 1.2;
  const option: EChartsOption = {
    grid: { top: 8, bottom: 8, left: 80, right: 20 },
    xAxis: { type: "value", max, show: false },
    yAxis: {
      type: "category",
      data: data.map(d => d.label),
      axisLine: { show: false }, axisTick: { show: false },
      axisLabel: { color: "#94A3B8", fontSize: 11 }
    },
    series: [{
      type: "bar",
      data: data.map(d => ({ value: d.value, itemStyle: { color: d.color ?? "#22D3EE", borderRadius: 2 } })),
      barMaxWidth: 14,
      label: { show: true, position: "right", color: "#94A3B8", fontSize: 11,
        formatter: (p: unknown) => {
          const v = (p as { value?: number }).value
          return typeof v === "number" ? v.toLocaleString() : String(v ?? "")
        }
      }
    }],
    tooltip: {
      trigger: "axis", axisPointer: { type: "shadow" },
      backgroundColor: "#172235", borderColor: "#243247",
      textStyle: { color: "#F1F5F9", fontSize: 11 },
    }
  };
  return <ReactECharts option={option} style={{ height, width: "100%" }} opts={{ renderer: "svg" }} />;
}
