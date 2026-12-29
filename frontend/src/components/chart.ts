import { useEffect, useRef, useState } from "react";

/** The width of the box a chart is drawn in. */
export function useWidth() {
  const [width, setWidth] = useState(800);
  const frame = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!frame.current || !window.ResizeObserver) return;
    const watcher = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width || 800));
    watcher.observe(frame.current);
    return () => watcher.disconnect();
  }, []);
  return [frame, width] as const;
}

export function ticks(low: number, high: number): number[] {
  const rough = (high - low || high || 1) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = ([1, 2, 2.5, 5, 10].find((s) => s * power >= rough) ?? 10) * power;
  const found = [];
  for (let i = Math.floor(low / step); i * step < high + step; i++) found.push(i * step);
  return found;
}

/** Where a new month or year starts. `long` labels years only. */
export function dateTicks(days: string[], count: number, long: boolean): [number, string][] {
  const found: [number, string][] = [];
  const size = long ? 4 : 7;
  days.forEach((day, i) => {
    if (i > 0 && day.slice(0, size) !== days[i - 1].slice(0, size)) {
      const date = new Date(`${day}T00:00:00Z`);
      const month = date.toLocaleDateString("en-US", { timeZone: "UTC", month: "short" });
      found.push([i, long ? day.slice(0, 4) : month === "Jan" ? `Jan ${day.slice(0, 4)}` : month]);
    }
  });
  const every = Math.ceil(found.length / count);
  return found.filter((_, i) => i % every === 0);
}

/** A gap in prices is a gap in the line, never a straight guess across it. */
export function path(values: (number | null)[], x: (i: number) => number, y: (v: number) => number): string {
  let pen = false;
  return values
    .map((v, i) => {
      if (v === null) {
        pen = false;
        return "";
      }
      const step = `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
      pen = true;
      return step;
    })
    .join("");
}
