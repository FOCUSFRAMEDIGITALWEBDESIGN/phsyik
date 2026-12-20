import { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";

// Dark-mode chart chrome (validated reference palette, dark steps).
export const C = {
  s1: "#338ced",
  s2: "#e76624",
  s3: "#00a888",
  s4: "#d28e05",
  s5: "#e24d8b",
  s6: "#0aac23",
  s7: "#9887ef",
  s8: "#eb6263",
  ink: "#efefef",
  ink2: "#9c9c9c",
  grid: "#303030",
  axis: "#474747",
  surface: "#191919",
  good: "#0aac23",
  crit: "#dc3c3d",
  warn: "#fbb315",
};
export const SERIES = [C.s1, C.s2, C.s3, C.s4, C.s5, C.s6, C.s7, C.s8];
// diverging blue <-> gray <-> red (polarity: positive = blue, negative = red)
export const DIVERGING: [number, string][] = [
  [0, "#eb6263"],
  [0.25, "#a5454a"],
  [0.5, "#383838"],
  [0.75, "#1b64be"],
  [1, "#6aabf1"],
];
export const SEQUENTIAL: [number, string][] = [
  [0, "#0e3d7e"],
  [0.5, "#2370cd"],
  [1, "#9dc8f7"],
];

type Props = {
  data: Partial<Plotly.Data>[];
  layout?: Partial<Plotly.Layout>;
  height?: number;
  className?: string;
};

export default function Plot({ data, layout, height = 320, className }: Props) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!ref.current) return;
    const base: Partial<Plotly.Layout> = {
      paper_bgcolor: C.surface,
      plot_bgcolor: C.surface,
      font: { family: "system-ui, -apple-system, Segoe UI, sans-serif", color: C.ink2, size: 11 },
      margin: { l: 56, r: 16, t: 28, b: 40 },
      height,
      hovermode: "closest",
      hoverlabel: { bgcolor: "#222", bordercolor: "#474747", font: { color: C.ink } },
      legend: { orientation: "h", y: 1.12, x: 0, font: { color: C.ink2 } },
      xaxis: { gridcolor: C.grid, linecolor: C.axis, zerolinecolor: C.axis, automargin: true },
      yaxis: { gridcolor: C.grid, linecolor: C.axis, zerolinecolor: C.axis, automargin: true },
    };
    const merged = {
      ...base,
      ...layout,
      xaxis: { ...base.xaxis, ...(layout?.xaxis ?? {}) },
      yaxis: { ...base.yaxis, ...(layout?.yaxis ?? {}) },
    } as Partial<Plotly.Layout>;
    Plotly.react(ref.current, data as Plotly.Data[], merged, { displaylogo: false, responsive: true });
  }, [data, layout, height]);
  useEffect(() => {
    const el = ref.current;
    return () => {
      if (el) Plotly.purge(el);
    };
  }, []);
  return <div ref={ref} className={className} style={{ width: "100%", minHeight: height }} />;
}
