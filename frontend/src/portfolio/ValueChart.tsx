import { type KeyboardEvent, useState } from "react";
import type { Performance } from "../api";
import { dateTicks, ticks, useWidth } from "../components/chart";
import { Explain } from "../components/Explain";
import { Grid } from "../components/Tables";
import { Toggle } from "../components/Toggle";
import { Card } from "../components/ui";
import { calendarDate, percent } from "../format";
import { gain, money } from "./words";

const HEIGHT = 280;
const EDGE = { top: 12, right: 4, bottom: 28, left: 68 };
type Mode = "value" | "growth";
type Dot = { day: string; value: number | null; put_in: number };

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

export function ValueChart({ data }: { data: Performance }) {
  const [mode, setMode] = useState<Mode>("value");
  const [at, setAt] = useState<number | null>(null);
  const [frame, width] = useWidth();
  const growing = mode === "growth" && !!data.time;
  const days: Dot[] = growing
    ? data.days.filter((d) => d.growth !== undefined).map((d) => ({ day: d.day, value: d.growth! * 100, put_in: 100 }))
    : data.days;
  const numbers = days.flatMap((d) => (d.value === null ? [d.put_in] : [d.value, d.put_in]));
  const levels = ticks(Math.min(...numbers), Math.max(...numbers));
  const [low, high] = [levels[0], levels[levels.length - 1]];
  const last = days.length - 1;
  const shown = Math.min(at ?? last, last);
  const x = (i: number) => EDGE.left + (i / Math.max(1, last)) * (width - EDGE.left - EDGE.right);
  const y = (v: number) => EDGE.top + (1 - (v - low) / (high - low)) * (HEIGHT - EDGE.top - EDGE.bottom);
  const point = days[shown];
  const names = growing ? ["$100 invested at the start", "The $100 itself"] : ["Value", "Money put in, less money taken out"];
  const words =
    point.value === null
      ? `${calendarDate(point.day)}: value unavailable, ${money(point.put_in)} put in`
      : growing
        ? `${calendarDate(point.day)}: $100 became ${money(point.value)}`
        : `${calendarDate(point.day)}: value ${money(point.value)}, ${money(point.put_in)} put in`;
  const digits = high - low < 10 ? 2 : 0;
  const monthly = days.filter((d, i) => i === last || d.day.slice(0, 7) !== days[i + 1].day.slice(0, 7));

  function onKey(event: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -21, PageDown: 21 }[event.key];
    if (event.key === "Home") setAt(0);
    else if (event.key === "End") setAt(last);
    else if (step) setAt(Math.max(0, Math.min(last, shown + step)));
    else return;
    event.preventDefault();
  }

  return (
    <Card title="Over time" aside={`End of day, to ${calendarDate(data.to!)}`}>
      {data.time && (
        <Toggle
          label="What to show"
          value={mode}
          options={[
            ["value", "Value"],
            ["growth", "Growth of $100"],
          ]}
          onChange={(next) => {
            setMode(next);
            setAt(null);
          }}
        />
      )}
      <p className="figures mt-3 min-h-12 sm:min-h-6" aria-live="polite">{words}</p>
      <ul className="mt-1 flex flex-wrap gap-x-6 text-sm text-muted">
        {names.map((name, i) => (
          <li key={name} className="flex items-center gap-2">
            <svg width="24" height="8" aria-hidden>
              <line x1="0" x2="24" y1="4" y2="4" strokeWidth={2} strokeDasharray={i ? "4 4" : undefined} className={i ? "stroke-muted" : "stroke-accent"} />
            </svg>
            {name}
          </li>
        ))}
      </ul>
      <div ref={frame} className="mt-2">
        <svg
          width={width}
          height={HEIGHT}
          className="block max-w-full touch-pan-y"
          role="slider"
          tabIndex={0}
          aria-label="Portfolio over time. Use the arrow keys to read each day."
          aria-valuemin={0}
          aria-valuemax={last}
          aria-valuenow={shown}
          aria-valuetext={words}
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
              <text x={EDGE.left - 10} y={y(level)} dy="0.32em" textAnchor="end" className="figures fill-muted text-xs">
                {level < 0 && "−"}${Math.abs(level).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}
              </text>
            </g>
          ))}
          {dateTicks(days.map((d) => d.day), width < 500 ? 4 : 8, days.length > 400).map(([i, text]) => (
            <text key={i} x={Math.min(x(i), width - 30)} y={HEIGHT - 6} textAnchor="middle" className="fill-muted text-xs">
              {text}
            </text>
          ))}
          <path d={path(days.map((d) => d.put_in), x, y)} className="fill-none stroke-muted" strokeWidth={2} strokeDasharray="4 4" />
          <path d={path(days.map((d) => d.value), x, y)} className="fill-none stroke-accent" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
          {at !== null && (
            <>
              <line x1={x(shown)} x2={x(shown)} y1={EDGE.top} y2={HEIGHT - EDGE.bottom} className="stroke-control" />
              {point.value !== null && <circle cx={x(shown)} cy={y(point.value)} r={5} strokeWidth={2} className="fill-accent stroke-card" />}
            </>
          )}
        </svg>
      </div>
      <div className="mt-2 text-sm text-muted">
        <Explain id={growing ? "time_weighted" : "money_put_in"}>
          {growing ? "Deposits and withdrawals have no effect on this line" : "The gap between the lines is your gain or loss"}
        </Explain>
      </div>
      <details className="mt-2">
        <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Show month ends as a table</summary>
        <Grid
          label="Month ends"
          corner="Last day of data"
          columns={growing ? ["$100 became", "Change"] : ["Value", "Money put in", "Gain or loss"]}
          rows={monthly.toReversed().map((d) => ({
            head: calendarDate(d.day),
            cells: growing
              ? [money(d.value!), percent(d.value! / 100 - 1)]
              : [d.value === null ? "Unavailable" : money(d.value), money(d.put_in), d.value === null ? "Unavailable" : gain(d.value - d.put_in)],
          }))}
        />
      </details>
    </Card>
  );
}
