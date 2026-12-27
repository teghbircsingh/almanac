import { ArrowLeft, ArrowLeftRight, ArrowRight } from "lucide-react";
import { Fragment, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { type CompareChoice, type Comparison, useApi } from "../api";
import { Explain, ExplainProvider, useEntry } from "../components/Explain";
import { Movement } from "../components/Movement";
import { Grid } from "../components/Tables";
import { Badge, Card, Loading, Page, Problem } from "../components/ui";
import { LinkDialog } from "../connections/LinkDialog";
import { shortName } from "../connections/words";
import { calendarDate, metricValue } from "../format";

function Chooser(props: { label: string; value: string; other: string; choices: CompareChoice[]; onChange: (ref: string) => void }) {
  const option = (c: CompareChoice) => (
    <option key={c.ref} value={c.ref} disabled={c.ref === props.other}>
      {c.name}{c.ticker ? ` (${c.ticker})` : ""}
    </option>
  );
  return (
    <label className="block min-w-0 grow basis-64 font-medium">
      {props.label}
      <select
        value={props.value}
        onChange={(e) => props.onChange(e.target.value)}
        className="mt-1 block min-h-11 w-full rounded-xl border border-control bg-card px-3 font-normal"
      >
        <option value="">Choose a company</option>
        <optgroup label="Downloaded">{props.choices.filter((c) => c.company_id !== null).map(option)}</optgroup>
        <optgroup label="On the connections map only">{props.choices.filter((c) => c.company_id === null).map(option)}</optgroup>
      </select>
    </label>
  );
}

function Relations({ c }: { c: Comparison }) {
  const r = c.relations;
  const [open, setOpen] = useState<string | null>(null);
  const name = (key: string) => shortName(r.nodes.find((n) => n.key === key)?.name ?? key);
  const step = (id: string, from: string) => {
    const link = r.links.find((l) => l.key === id)!;
    const Icon = link.two_way ? ArrowLeftRight : link.from === from ? ArrowRight : ArrowLeft;
    const kind = r.kinds.find((k) => k.id === link.type)?.label ?? link.type;
    return (
      <button type="button" onClick={() => setOpen(id)} aria-label={`${kind}, ${name(link.from)} ${link.two_way ? "and" : "to"} ${name(link.to)}${link.active ? "" : ", ended"}. See the evidence`} className={`inline-flex min-h-11 items-center gap-2 px-2 text-sm underline underline-offset-4 ${link.direct ? "" : "text-muted"}`}>
        <Icon size={18} aria-hidden /> {kind}{!link.active && " (ended)"}
      </button>
    );
  };
  const pill = "inline-flex min-h-11 items-center rounded-xl border bg-card px-3 font-medium";
  const row = (stops: string[], links: string[]) => (
    <span className="flex flex-wrap items-center gap-1">
      {stops.map((s, i) => (
        <Fragment key={s}>
          <span className={`${pill} ${i === 0 || i === stops.length - 1 ? "border-accent" : "border-line"}`}>{name(s)}</span>
          {i < links.length && step(links[i], s)}
        </Fragment>
      ))}
    </span>
  );
  const ends = [c.a.map_key!, c.b.map_key!];
  return (
    <Card title="How they are connected" aside="From filings">
      {r.missing ? (
        <p>Unknown. {r.missing}</p>
      ) : (
        <div className="space-y-4">
          {r.direct.length === 0 && r.paths.length === 0 && (
            <p>
              No defensible connection found. The map has gaps, so this does not prove that there is none.
            </p>
          )}
          {r.direct.length > 0 && (
            <div>
              <h3 className="mb-2 font-medium">Between the two</h3>
              <ul className="space-y-2">{r.direct.map((id) => <li key={id}>{row(ends, [id])}</li>)}</ul>
            </div>
          )}
          {r.paths.length > 0 && (
            <div>
              <h3 className="mb-2 font-medium">Through others</h3>
              <ul className="space-y-3">
                {r.paths.map((p) => (
                  <li key={p.links.join()} className="flex flex-wrap items-center gap-2">
                    {row(p.stops, p.links)}
                    {p.indirect && <Badge>Includes an indirect link</Badge>}
                    {p.ended && <Badge tone="warn">Includes an ended link</Badge>}
                  </li>
                ))}
              </ul>
              {r.more_paths > 0 && <p className="mt-2 text-sm text-muted">{r.more_paths} more not shown.</p>}
            </div>
          )}
          <p className="text-sm text-muted">
            Arrows point to whoever receives the goods, the license or the money. Select a link to see its
            document. A chain shows that a problem could travel, not that it will.{" "}
            <Link to={`/connections?center=${c.a.map_key}`} className="underline underline-offset-4">Open the map</Link>
          </p>
        </div>
      )}
      {open && <LinkDialog set={r} id={open} onClose={() => setOpen(null)} />}
    </Card>
  );
}

const STATES = {
  found: ["Found", "good"],
  not_found: ["Not found", "neutral"],
  unknown: ["Unknown", "warn"],
} as const;

function Explanations({ c }: { c: Comparison }) {
  return (
    <Card title="What might explain a shared pattern">
      <p className="-mt-2 mb-3 max-w-3xl text-muted">
        “Found” means that they have it in common. It does not prove that it is why their prices move together.
      </p>
      <ul className="divide-y divide-line">
        {c.explanations.map((e) => (
          <li key={e.id} className="grid gap-x-4 gap-y-1 py-3 sm:grid-cols-[14rem_7rem_1fr]">
            <span className="font-medium">{e.title}</span>
            <span><Badge tone={STATES[e.state][1]}>{STATES[e.state][0]}</Badge></span>
            <span className="text-muted">{e.text}</span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function RowName({ id }: { id: string }) {
  return <Explain id={id}>{useEntry(id)?.title ?? id.replaceAll("_", " ")}</Explain>;
}

function Figures({ c }: { c: Comparison }) {
  const f = c.figures;
  return (
    <Card title="Side by side" aside="Latest year">
      {f.missing ? (
        <p>Unavailable. {f.missing}</p>
      ) : (
        <>
          {f.differences.length > 0 && (
            <>
              <h3 className="font-medium">Largest differences</h3>
              <ul className="mb-4 list-disc space-y-1 pl-5">{f.differences.map((d) => <li key={d}>{d}</li>)}</ul>
            </>
          )}
          {f.notes.map((n) => (
            <p key={n} role="note" className="mb-3 rounded-xl bg-ivory px-4 py-3 text-gold"><b>Check this:</b> {n}</p>
          ))}
          <Grid
            label="Figures side by side"
            corner="Figure"
            columns={[c.a, c.b].map((x) => (
              <span key={x.ref}>{x.name}<span className="block font-normal">{x.year}</span></span>
            ))}
            rows={f.rows.map((r) => ({
              head: <RowName id={r.id} />,
              cells: [r.a, r.b].map((v, i) =>
                v.value === null ? (
                  <span key={i} className="text-sm text-muted" title={v.missing ?? undefined}>
                    Unavailable<span className="sr-only">. {v.missing}</span>
                  </span>
                ) : (
                  <span key={i}>
                    {metricValue(v.value, v.unit, v.currency)}
                    {v.filed_on && (
                      <span className="block text-sm text-muted">
                        {v.url ? <a href={v.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">Filed {calendarDate(v.filed_on)}</a> : `Filed ${calendarDate(v.filed_on)}`}
                      </span>
                    )}
                  </span>
                ),
              ),
            }))}
          />
          <p className="mt-3 text-sm text-muted">
            From SEC filings and Alpaca prices. Companies sort costs differently, so a gap in margins can be a gap in bookkeeping.
          </p>
        </>
      )}
    </Card>
  );
}

function Result({ a, b }: { a: string; b: string }) {
  const { data: c, error, reload } = useApi<Comparison>(`compare?${new URLSearchParams({ a, b })}`);
  if (!c) return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Comparing…" />;
  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl">{c.a.name} and {c.b.name}</h2>
        <p className="max-w-3xl text-[17px]">{c.takeaway}</p>
        <p className="flex flex-wrap gap-x-6">
          {[c.a, c.b].map((x) =>
            x.company_id !== null ? (
              <Link key={x.ref} to={`/companies/${x.company_id}`} className="inline-flex min-h-11 items-center underline underline-offset-4">Open {x.name}</Link>
            ) : (
              <span key={x.ref} className="inline-flex min-h-11 items-center text-muted">{x.name} is not downloaded</span>
            ),
          )}
        </p>
      </div>
      <Relations c={c} />
      <Movement data={c.movement} names={{ a: c.a.name, b: c.b.name }} onReload={reload} />
      <Explanations c={c} />
      <Figures c={c} />
    </div>
  );
}

function ComparePage() {
  const [params, setParams] = useSearchParams();
  const choices = useApi<CompareChoice[]>("compare/choices");
  const list = choices.data ?? [];
  // A link may use a company's name on the map, even after it was downloaded.
  const real = (ref: string | null) => list.find((c) => c.ref === ref || c.map_key === ref)?.ref ?? "";
  const [a, b] = [real(params.get("a")), real(params.get("b"))];
  const set = (key: "a" | "b", ref: string) => setParams({ a, b, [key]: ref });
  return (
    <Page title="Compare" intro="How two companies are connected, how closely their prices move, and where they differ.">
      <div className="space-y-8">
        {choices.error && !choices.data && <Problem message={choices.error} onRetry={choices.reload} />}
        {!choices.error && !choices.data && <Loading label="Loading companies…" />}
        {choices.data && (
          <div className="flex flex-wrap gap-4">
            <Chooser label="First company" value={a} other={b} choices={list} onChange={(r) => set("a", r)} />
            <Chooser label="Second company" value={b} other={a} choices={list} onChange={(r) => set("b", r)} />
          </div>
        )}
        {choices.data && !(a && b) && <p className="text-muted">Choose two companies to start.</p>}
        {a && b && <Result key={`${a} ${b}`} a={a} b={b} />}
      </div>
    </Page>
  );
}

export function Compare() {
  return (
    <ExplainProvider>
      <ComparePage />
    </ExplainProvider>
  );
}
