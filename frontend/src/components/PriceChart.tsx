import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { type PriceDay, type Prices } from "../api";
import { calendarDate, price } from "../format";
import { Explain } from "./Explain";
import { Toggle } from "./Toggle";
import { Card, Change } from "./ui";

type Range = "1M" | "3M" | "YTD" | "1Y" | "5Y" | "Max";
type Kind = "price" | "return";
const HEIGHT = 280;
const EDGE = { top: 12, right: 4, bottom: 28, left: 60 };

/** The first day a range should show, or null when it means everything. */
export function rangeStart(range: Range, last: string): string | null {
  if (range === "Max") return null;
  if (range === "YTD") return `${Number(last.slice(0, 4)) - 1}-12-31`;
  const date = new Date(`${last}T00:00:00Z`);
  const months = { "1M": 1, "3M": 3, "1Y": 12, "5Y": 60 }[range];
  const day = date.getUTCDate();
  date.setUTCMonth(date.getUTCMonth() - months);
  if (date.getUTCDate() !== day) date.setUTCDate(0); // e.g. Feb 31 becomes the end of February
  return date.toISOString().slice(0, 10);
}

/** Only ranges the data fully covers, plus "Max". */
export function ranges(days: PriceDay[]): Range[] {
  const last = days[days.length - 1][0];
  return (["1M", "3M", "YTD", "1Y", "5Y", "Max"] as const).filter((r) => {
    const start = rangeStart(r, last);
    return start === null || days[0][0] <= start;
  });
}

/** From the last close on or before the start, so the change covers the whole range. */
export function within(days: PriceDay[], range: Range): PriceDay[] {
  const start = rangeStart(range, days[days.length - 1][0]);
  if (start === null) return days;
  const after = days.findIndex((d) => d[0] > start);
  return days.slice(Math.max(0, after - 1));
}

export function ticks(low: number, high: number): number[] {
  const rough = (high - low || high || 1) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = ([1, 2, 2.5, 5, 10].find((s) => s * power >= rough) ?? 10) * power;
  const found = [];
  for (let i = Math.floor(low / step); i * step < high + step; i++) found.push(i * step);
  return found;
}

function dateTicks(days: PriceDay[], count: number): [number, string][] {
  const long = days.length > 400;
  const found: [number, string][] = [];
  const size = long ? 4 : 7;
  days.forEach(([day], i) => {
    if (i > 0 && day.slice(0, size) !== days[i - 1][0].slice(0, size)) {
      const date = new Date(`${day}T00:00:00Z`);
      const month = date.toLocaleDateString("en-US", { timeZone: "UTC", month: "short" });
      found.push([i, long ? day.slice(0, 4) : month === "Jan" ? `Jan ${day.slice(0, 4)}` : month]);
    }
  });
  const every = Math.ceil(found.length / count);
  return found.filter((_, i) => i % every === 0);
}

export function PriceChart({ data }: { data: Prices }) {
  const choices = ranges(data.days);
  const [range, setRange] = useState<Range>(choices.includes("1Y") ? "1Y" : "Max");
  const [kind, setKind] = useState<Kind>("price");
  const [at, setAt] = useState<number | null>(null);
  const [width, setWidth] = useState(800);
  const frame = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!frame.current || !window.ResizeObserver) return;
    const watcher = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width || 800));
    watcher.observe(frame.current);
    return () => watcher.disconnect();
  }, []);

  const days = within(data.days, range);
  const value = (d: PriceDay) => (kind === "price" ? d[2] : d[3]);
  const values = days.map(value);
  const levels = ticks(Math.min(...values), Math.max(...values));
  const [low, high] = [levels[0], levels[levels.length - 1]];
  const x = (i: number) =>
    EDGE.left + (i / Math.max(1, days.length - 1)) * (width - EDGE.left - EDGE.right);
  const y = (v: number) =>
    EDGE.top + (1 - (v - low) / (high - low)) * (HEIGHT - EDGE.top - EDGE.bottom);
  const last = days.length - 1;
  const shown = Math.min(at ?? last, last);
  const change = values[shown] / values[0] - 1;
  const digits = high < 10 ? 2 : levels.some((l) => l % 1) ? 1 : 0;
  // Month ends for the table: the same numbers without needing a mouse.
  const monthly = days.filter(
    (d, i) => i === last || d[0].slice(0, 7) !== days[i + 1][0].slice(0, 7),
  );

  function onKey(event: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -21, PageDown: 21 }[event.key];
    if (event.key === "Home") setAt(0);
    else if (event.key === "End") setAt(last);
    else if (step) setAt(Math.max(0, Math.min(last, shown + step)));
    else return;
    event.preventDefault();
  }

  return (
    <Card title="Price history" aside={`${data.source}, end of day, ${data.currency}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Toggle
          label="Time range"
          value={range}
          options={choices.map((r) => [r, r] as const)}
          onChange={(r) => {
            setRange(r);
            setAt(null);
          }}
        />
        <Toggle
          label="What to show"
          value={kind}
          options={[
            ["price", "Price"],
            ["return", "With dividends"],
          ]}
          onChange={setKind}
        />
      </div>
      <p className="figures mt-3 flex flex-wrap items-baseline gap-x-3" aria-live="polite">
        <span className="font-serif text-2xl">{price(values[shown])}</span>
        <span className="text-muted">{calendarDate(days[shown][0])}</span>
        <Change percent={change * 100} />
        <span className="text-muted">since {calendarDate(days[0][0])}</span>
      </p>
      <div ref={frame} className="mt-2">
        <svg
          width={width}
          height={HEIGHT}
          className="block max-w-full touch-pan-y"
          role="slider"
          tabIndex={0}
          aria-label="Price chart. Use the arrow keys to read each day."
          aria-valuemin={0}
          aria-valuemax={last}
          aria-valuenow={shown}
          aria-valuetext={`${calendarDate(days[shown][0])}: ${price(values[shown])}`}
          onKeyDown={onKey}
          onBlur={() => setAt(null)}
          onPointerLeave={() => setAt(null)}
          onPointerMove={(event) => {
            const left = event.currentTarget.getBoundingClientRect().left;
            const share = (event.clientX - left - EDGE.left) / (width - EDGE.left - EDGE.right);
            setAt(Math.round(Math.max(0, Math.min(1, share)) * last));
          }}
        >
          {levels.map((level) => (
            <g key={level}>
              <line x1={EDGE.left} x2={width} y1={y(level)} y2={y(level)} className="stroke-line" />
              <text
                x={EDGE.left - 10}
                y={y(level)}
                dy="0.32em"
                textAnchor="end"
                className="figures fill-muted text-xs"
              >
                ${level.toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}
              </text>
            </g>
          ))}
          {dateTicks(days, width < 500 ? 4 : 8).map(([i, text]) => (
            <text
              key={i}
              x={Math.min(x(i), width - 30)}
              y={HEIGHT - 6}
              textAnchor="middle"
              className="fill-muted text-xs"
            >
              {text}
            </text>
          ))}
          <path
            d={values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("")}
            className="fill-none stroke-accent"
            strokeWidth={2}
            strokeLinejoin="round"
            strokeLinecap="round"
          />
          {at !== null && (
            <>
              <line x1={x(shown)} x2={x(shown)} y1={EDGE.top} y2={HEIGHT - EDGE.bottom} className="stroke-control" />
              <circle cx={x(shown)} cy={y(values[shown])} r={5} strokeWidth={2} className="fill-accent stroke-card" />
            </>
          )}
        </svg>
      </div>
      <div className="mt-2 text-sm text-muted">
        <Explain id={kind === "price" ? "split_adjusted" : "total_return"}>
          {kind === "price"
            ? "Adjusted for splits, not for dividends"
            : "Adjusted for splits, with dividends reinvested"}
        </Explain>
        {data.spin_offs > 0 && (
          <p>
            Not adjusted for {data.spin_offs} spin-off{data.spin_offs > 1 && "s"}, where owners also
            received shares of another company. The price drop on that day is not a real loss.
          </p>
        )}
      </div>
      <details className="mt-2">
        <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">
          Show month-end prices as a table
        </summary>
        <div className="max-h-80 overflow-y-auto">
          <table className="figures w-full text-right text-sm">
            <thead className="sticky top-0 bg-card text-muted">
              <tr>
                <th className="py-2 text-left font-medium">Last day of data</th>
                <th className="font-medium">As traded</th>
                <th className="font-medium">Split-adjusted</th>
                <th className="font-medium">With dividends</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {monthly.toReversed().map((d) => (
                <tr key={d[0]}>
                  <th scope="row" className="py-1.5 text-left font-normal">{calendarDate(d[0])}</th>
                  <td>{price(d[1])}</td>
                  <td>{price(d[2])}</td>
                  <td>{price(d[3])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </Card>
  );
}
