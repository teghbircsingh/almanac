import { type KeyboardEvent, useState } from "react";
import { dateTicks, path, ticks, useWidth } from "./chart";

const HEIGHT = 280;
const EDGE = { top: 12, right: 4, bottom: 28, left: 68 };
/** Each look has its own dashes, so lines can be told apart without color. */
const LOOKS = {
  main: ["stroke-accent", undefined],
  other: ["stroke-gold", "10 4"],
  base: ["stroke-muted", "3 4"],
} as const;
export type Line = { name: string; values: (number | null)[]; look: keyof typeof LOOKS };

/** Lines over the same days, read by mouse or arrow keys. The main line comes first. */
export function LineChart(props: {
  label: string;
  days: string[];
  lines: Line[];
  say: (index: number) => string;
  tick: (value: number, wide: boolean) => string;
}) {
  const { days, lines } = props;
  const [at, setAt] = useState<number | null>(null);
  const [frame, width] = useWidth();
  const numbers = lines.flatMap((l) => l.values).filter((v) => v !== null);
  const levels = ticks(Math.min(...numbers), Math.max(...numbers));
  const [low, high] = [levels[0], levels[levels.length - 1]];
  const last = days.length - 1;
  const shown = Math.min(at ?? last, last);
  const x = (i: number) => EDGE.left + (i / Math.max(1, last)) * (width - EDGE.left - EDGE.right);
  const y = (v: number) => EDGE.top + (1 - (v - low) / (high - low)) * (HEIGHT - EDGE.top - EDGE.bottom);
  const words = props.say(shown);

  function onKey(event: KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -21, PageDown: 21 }[event.key];
    if (event.key === "Home") setAt(0);
    else if (event.key === "End") setAt(last);
    else if (step) setAt(Math.max(0, Math.min(last, shown + step)));
    else return;
    event.preventDefault();
  }

  return (
    <>
      <p className="figures mt-3 min-h-12 sm:min-h-6" aria-live="polite">{words}</p>
      {lines.length > 1 && (
        <ul className="mt-1 flex flex-wrap gap-x-6 text-sm text-muted">
          {lines.map((line) => (
            <li key={line.name} className="flex items-center gap-2">
              <svg width="28" height="8" aria-hidden>
                <line x1="0" x2="28" y1="4" y2="4" strokeWidth={2} strokeDasharray={LOOKS[line.look][1]} className={LOOKS[line.look][0]} />
              </svg>
              {line.name}
            </li>
          ))}
        </ul>
      )}
      <div ref={frame} className="mt-2">
        <svg
          width={width}
          height={HEIGHT}
          className="block max-w-full touch-pan-y"
          role="slider"
          tabIndex={0}
          aria-label={`${props.label}. Use the arrow keys to read each day.`}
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
                {props.tick(level, high - low >= 10)}
              </text>
            </g>
          ))}
          {dateTicks(days, width < 500 ? 4 : 8, days.length > 400).map(([i, text]) => (
            <text key={i} x={Math.min(x(i), width - 30)} y={HEIGHT - 6} textAnchor="middle" className="fill-muted text-xs">
              {text}
            </text>
          ))}
          {lines.toReversed().map((line) => (
            <path
              key={line.name}
              d={path(line.values, x, y)}
              className={`fill-none ${LOOKS[line.look][0]}`}
              strokeWidth={2}
              strokeDasharray={LOOKS[line.look][1]}
              strokeLinejoin="round"
              strokeLinecap={LOOKS[line.look][1] ? "butt" : "round"}
            />
          ))}
          {at !== null && (
            <>
              <line x1={x(shown)} x2={x(shown)} y1={EDGE.top} y2={HEIGHT - EDGE.bottom} className="stroke-control" />
              {lines[0].values[shown] !== null && <circle cx={x(shown)} cy={y(lines[0].values[shown]!)} r={5} strokeWidth={2} className="fill-accent stroke-card" />}
            </>
          )}
        </svg>
      </div>
    </>
  );
}

/** Dollars on the side of a chart. */
export function dollars(value: number, wide: boolean): string {
  const digits = wide ? 0 : 2;
  return `${value < 0 ? "−" : ""}$${Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
}
