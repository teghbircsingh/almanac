import { type KeyboardEvent, useState } from "react";
import { type Movement as Data, request } from "../api";
import { calendarDate, percent } from "../format";
import { dateTicks, ticks, useWidth } from "./chart";
import { Explain } from "./Explain";
import { Grid } from "./Tables";
import { Toggle } from "./Toggle";
import { Button, Card } from "./ui";

type Ready = Extract<Data, { missing: null }>;
type Names = { a: string; b: string };
const number = (v: number) => v.toFixed(2).replace("-", "−");
const range = (r: [number, number] | null) => (r ? `${number(r[0])} to ${number(r[1])}` : "Unavailable");
const signed = (v: number) => (v > 0 ? `+${percent(v)}` : percent(v));

/** Arrow keys move by one, Page keys by twenty, Home and End jump to the ends. */
function moveTo(event: KeyboardEvent, now: number, last: number): number | null {
  const step = { ArrowLeft: -1, ArrowRight: 1, PageUp: -20, PageDown: 20 }[event.key];
  const next = event.key === "Home" ? 0 : event.key === "End" ? last : step ? now + step : null;
  if (next === null) return null;
  event.preventDefault();
  return Math.max(0, Math.min(last, next));
}

function Scatter({ points, names }: { points: Ready["points"]; names: Names }) {
  const [at, setAt] = useState<number | null>(null);
  const [frame, full] = useWidth();
  const width = Math.min(full, 560);
  const height = Math.min(400, width);
  const edge = { left: 52, right: 10, top: 12, bottom: 44 };
  const scale = (values: number[]) => {
    const t = ticks(Math.min(0, ...values), Math.max(0, ...values));
    return { t, low: t[0], size: t[t.length - 1] - t[0] };
  };
  const h = scale(points.map((p) => p[1]));
  const v = scale(points.map((p) => p[2]));
  const x = (n: number) => edge.left + ((n - h.low) / h.size) * (width - edge.left - edge.right);
  const y = (n: number) => height - edge.bottom - ((n - v.low) / v.size) * (height - edge.top - edge.bottom);
  const last = points.length - 1;
  const shown = points[Math.min(at ?? last, last)];
  const label = (n: number) => `${Number((n * 100).toFixed(1))}%`.replace("-", "−");
  const words = `${calendarDate(shown[0])}: ${names.a} ${signed(shown[1])}, ${names.b} ${signed(shown[2])}`;
  return (
    <figure>
      <figcaption className="figures min-h-12 text-sm sm:min-h-6">{words}</figcaption>
      <div ref={frame}>
        <svg
          width={width}
          height={height}
          className="block max-w-full"
          role="slider"
          tabIndex={0}
          aria-label={`Daily moves of ${names.a} and ${names.b}. Use the arrow keys to read each day.`}
          aria-valuemin={0}
          aria-valuemax={last}
          aria-valuenow={Math.min(at ?? last, last)}
          aria-valuetext={words}
          onKeyDown={(e) => {
            const next = moveTo(e, Math.min(at ?? last, last), last);
            if (next !== null) setAt(next);
          }}
          onBlur={() => setAt(null)}
          onPointerLeave={() => setAt(null)}
          onPointerMove={(e) => {
            const box = e.currentTarget.getBoundingClientRect();
            const [px, py] = [e.clientX - box.left, e.clientY - box.top];
            let best = 0;
            let near = Infinity;
            points.forEach((p, i) => {
              const d = (x(p[1]) - px) ** 2 + (y(p[2]) - py) ** 2;
              if (d < near) [best, near] = [i, d];
            });
            setAt(best);
          }}
        >
          {h.t.map((n, i) => (
            <g key={n}>
              <line x1={x(n)} x2={x(n)} y1={edge.top} y2={height - edge.bottom} className={Math.abs(n) < 1e-9 ? "stroke-control" : "stroke-line"} />
              {(width > 420 || i % 2 === 0) && (
                <text x={x(n)} y={height - edge.bottom + 16} textAnchor="middle" className="figures fill-muted text-xs">{label(n)}</text>
              )}
            </g>
          ))}
          {v.t.map((n) => (
            <g key={n}>
              <line x1={edge.left} x2={width - edge.right} y1={y(n)} y2={y(n)} className={Math.abs(n) < 1e-9 ? "stroke-control" : "stroke-line"} />
              <text x={edge.left - 8} y={y(n)} dy="0.32em" textAnchor="end" className="figures fill-muted text-xs">{label(n)}</text>
            </g>
          ))}
          <text x={(edge.left + width) / 2} y={height - 6} textAnchor="middle" className="fill-muted text-xs">{names.a}, daily return →</text>
          {points.map((p) => (
            <circle key={p[0]} cx={x(p[1])} cy={y(p[2])} r={4} strokeWidth={1} className="fill-accent stroke-card" fillOpacity={0.65} />
          ))}
          {at !== null && <circle cx={x(shown[1])} cy={y(shown[2])} r={7} strokeWidth={2} className="fill-gold stroke-card" />}
        </svg>
      </div>
      <p className="mt-1 text-xs text-muted">Up and down: {names.b}, daily return. Each dot is one trading day.</p>
    </figure>
  );
}

function Rolling({ m }: { m: Ready }) {
  const [at, setAt] = useState<number | null>(null);
  const [frame, width] = useWidth();
  const height = 240;
  const edge = { left: 40, right: 6, top: 10, bottom: 26 };
  const line = m.rolling;
  const last = line.length - 1;
  const shown = Math.min(at ?? last, last);
  const x = (i: number) => edge.left + (i / Math.max(1, last)) * (width - edge.left - edge.right);
  const y = (v: number) => edge.top + ((1 - v) / 2) * (height - edge.top - edge.bottom);
  const words = `90 days to ${calendarDate(line[shown].day)}: ${number(line[shown].value)}`;
  return (
    <figure>
      <figcaption className="figures text-sm">{words}</figcaption>
      <div ref={frame}>
        <svg
          width={width}
          height={height}
          className="block max-w-full touch-pan-y"
          role="slider"
          tabIndex={0}
          aria-label="Correlation over time. Use the arrow keys to read each point."
          aria-valuemin={0}
          aria-valuemax={last}
          aria-valuenow={shown}
          aria-valuetext={words}
          onKeyDown={(e) => {
            const next = moveTo(e, shown, last);
            if (next !== null) setAt(next);
          }}
          onBlur={() => setAt(null)}
          onPointerLeave={() => setAt(null)}
          onPointerMove={(e) => {
            const left = e.currentTarget.getBoundingClientRect().left;
            const share = (e.clientX - left - edge.left) / (width - edge.left - edge.right);
            setAt(Math.round(Math.max(0, Math.min(1, share)) * last));
          }}
        >
          {[1, 0.5, 0, -0.5, -1].map((v) => (
            <g key={v}>
              <line x1={edge.left} x2={width} y1={y(v)} y2={y(v)} className={v === 0 ? "stroke-control" : "stroke-line"} />
              <text x={edge.left - 8} y={y(v)} dy="0.32em" textAnchor="end" className="figures fill-muted text-xs">{String(v).replace("-", "−")}</text>
            </g>
          ))}
          {dateTicks(line.map((p) => p.day), width < 500 ? 4 : 8, line.length > 100).map(([i, text]) => (
            <text key={i} x={Math.min(x(i), width - 20)} y={height - 6} textAnchor="middle" className="fill-muted text-xs">{text}</text>
          ))}
          <path d={line.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join("")} className="fill-none stroke-accent" strokeWidth={2} strokeLinejoin="round" />
          {at !== null && (
            <>
              <line x1={x(shown)} x2={x(shown)} y1={edge.top} y2={height - edge.bottom} className="stroke-control" />
              <circle cx={x(shown)} cy={y(line[shown].value)} r={5} strokeWidth={2} className="fill-accent stroke-card" />
            </>
          )}
        </svg>
      </div>
      <details>
        <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Show as a table</summary>
        <div className="max-h-80 overflow-y-auto">
          <table className="figures w-full text-right text-sm">
            <thead className="sticky top-0 bg-card text-muted">
              <tr><th className="py-2 text-left font-medium">90 days to</th><th className="font-medium">Correlation</th></tr>
            </thead>
            <tbody className="divide-y divide-line">
              {line.toReversed().filter((_, i) => i % 4 === 0).map((p) => (
                <tr key={p.day}><th scope="row" className="py-1.5 text-left font-normal">{calendarDate(p.day)}</th><td>{number(p.value)}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </figure>
  );
}

function MarketFund({ m, onLoaded }: { m: Ready; onLoaded: () => Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const fund = m.market_fund;
  async function load() {
    setBusy(true);
    setMessage(null);
    try {
      await request("market-fund", "POST");
      await onLoaded();
      setMessage({ ok: true, text: "Prices of the market fund are up to date." });
    } catch (error) {
      setMessage({ ok: false, text: (error as Error).message });
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="mt-4 border-t border-line pt-4">
      <h3 className="font-medium">
        <Explain id="market_adjusted">Is it these two, or the whole market?</Explain>
      </h3>
      <p>{m.market_words ?? "Unknown until Almanac has prices of a fund that follows the whole market."}</p>
      <p className="text-sm text-muted">
        {fund.to
          ? `Measured with ${fund.name} (${fund.ticker}), prices to ${calendarDate(fund.to)}, from Alpaca.`
          : `This uses ${fund.name} (${fund.ticker}), which holds about 500 large US companies. The download is free, uses your Alpaca keys, and takes a few megabytes.`}
      </p>
      <div className="mt-2 flex flex-wrap items-center gap-4">
        <Button tone="quiet" disabled={busy} onClick={load}>
          {busy ? "Downloading…" : fund.to ? "Update the market fund" : "Download the market fund"}
        </Button>
        <p role="status" className={message?.ok ? "text-positive" : "text-negative"}>{message?.text}</p>
      </div>
    </div>
  );
}

export function Movement({ data, names, onReload }: { data: Data; names: Names; onReload: () => Promise<void> }) {
  const [pick, setPick] = useState("1y");
  if (data.missing !== null) {
    return (
      <Card title="How their prices move together">
        <p>Unavailable. {data.missing}</p>
      </Card>
    );
  }
  const able = data.windows.filter((w) => w.value !== null);
  const w = able.find((x) => x.id === pick) ?? able.at(-1);
  return (
    <>
      <Card title="How their prices move together" aside={`${data.source}, to ${calendarDate(data.to)}`}>
        {!w ? (
          <p>Unavailable. {data.windows[0].missing}</p>
        ) : (
          <>
            <Toggle label="Time range" value={w.id} options={able.map((x) => [x.id, x.label] as const)} onChange={setPick} />
            <p className="figures mt-3 flex flex-wrap items-baseline gap-x-3">
              <span className="font-serif text-4xl">{number(w.value!)}</span>
              <span className="text-muted">
                <Explain id="correlation">Correlation</Explain>
              </span>
            </p>
            <p className="max-w-3xl">
              {w.words} The likely range is {range(w.range)}. It uses {w.days.toLocaleString("en-US")} trading days,
              from {calendarDate(w.from!)} to {calendarDate(w.to!)}.
            </p>
            {w.biggest && w.biggest.without !== null && (
              <p className="mt-1 max-w-3xl text-muted">
                The most unusual day was {calendarDate(w.biggest.day)}: {names.a} {signed(w.biggest.a)}, {names.b}{" "}
                {signed(w.biggest.b)}. Without that one day the correlation is {number(w.biggest.without)}.
              </p>
            )}
            <div className="mt-4">
              <Scatter points={data.points.slice(-w.days)} names={names} />
            </div>
          </>
        )}
        <MarketFund m={data} onLoaded={onReload} />
      </Card>
      <Card title="Every time range" aside="Calculated">
        <Grid
          label="Correlation by time range"
          corner="Trading days"
          columns={[<Explain key="c" id="correlation">Correlation</Explain>, <Explain key="r" id="correlation_range">Likely range</Explain>, <Explain key="m" id="market_adjusted">Without the market</Explain>]}
          rows={data.windows.map((x) => ({
            head: x.label,
            cells:
              x.value === null
                ? [<span key="m" className="whitespace-normal text-sm text-muted">Unavailable. {x.missing}</span>, "", ""]
                : [
                    number(x.value),
                    range(x.range),
                    x.market === null ? (
                      <span key="n" className="text-sm text-muted" title={x.market_missing ?? undefined}>Unavailable<span className="sr-only">. {x.market_missing}</span></span>
                    ) : (
                      `${number(x.market)} (${range(x.market_range)})`
                    ),
                  ],
          }))}
        />
      </Card>
      {data.rolling.length > 1 && (
        <Card title="Has it been steady?" aside="90 trading days at a time">
          {data.stability && <p className="-mt-2 mb-3">{data.stability}</p>}
          <Rolling m={data} />
          <div className="text-sm text-muted"><Explain id="rolling_correlation">How to read this line</Explain></div>
        </Card>
      )}
      <Card title="What this cannot tell you">
        <ul className="list-disc space-y-1 pl-5">
          {data.limits.map((l) => <li key={l}>{l}</li>)}
          {data.left_out > 0 && (
            <li>{data.left_out} spin-off {data.left_out > 1 ? "days are" : "day is"} left out, because the price drop on such a day is not a real loss.</li>
          )}
        </ul>
      </Card>
    </>
  );
}
