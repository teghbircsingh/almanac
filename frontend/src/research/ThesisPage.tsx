import { BookOpen, Check, FilePen, MessageSquare, Plus, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { type Point, type SavedValuation, type Scenario, type Thesis, type ThesisVersion, useApi } from "../api";
import { Grid } from "../components/Tables";
import { Toggle } from "../components/Toggle";
import { Badge, Button, Card, Change, Loading, Page, Problem } from "../components/ui";
import { calendarDate, dayOf, percent, price, worth } from "../format";
import { Assumptions } from "./Assumptions";
import { Out, Words } from "./Text";
import { ThesisForm } from "./ThesisForm";
import { VerdictLabel } from "./words";

function PointList({ title, points }: { title: string; points: Point[] }) {
  return (
    <div>
      <h3 className="font-medium">{title}</h3>
      {points.length === 0 && <p className="text-gold">None written. That is worth noticing.</p>}
      <ul className="list-disc space-y-1 pl-5">
        {points.map((p) => (
          <li key={p.text} className="wrap-anywhere">
            {p.text}
            {p.url && <> <Out href={p.url}>Source</Out></>}
            {p.from === "almanac" && (
              <span className="text-sm text-muted">
                {" "}From Almanac's figures
                {p.sources.map((s) => (
                  <span key={s.label}>, {s.url ? <Out href={s.url}>{s.label}</Out> : s.label}, {calendarDate(s.filed_on)}</span>
                ))}
              </span>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

function List({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <div>
      <h3 className="font-medium">{title}</h3>
      <ul className="list-disc space-y-1 pl-5">{items.map((x) => <li key={x} className="wrap-anywhere">{x}</li>)}</ul>
    </div>
  );
}

const CASES: [Scenario, string][] = [["bear", "Bear"], ["base", "Base"], ["bull", "Bull"]];

function Kept({ kept }: { kept: Omit<SavedValuation, "id"> }) {
  const { result } = kept;
  return (
    <div>
      <h3 className="font-medium">Valuation kept with it</h3>
      <p className="text-sm text-muted">
        {kept.name ?? "Your assumptions"}, saved {dayOf(kept.saved_at)}. An estimate.
        {result.price && ` The price was ${price(result.price.close)} on ${calendarDate(result.price.day)}.`}
      </p>
      {result.problem || !result.worth || !result.rates || !result.unit ? (
        <p>No estimate. {result.problem}</p>
      ) : (
        <Grid
          label="Valuation kept with this thesis"
          corner="Scenario"
          columns={result.rates.map((r) => `${percent(r)} rate`)}
          rows={CASES.map(([id, name]) => ({
            head: name,
            cells: result.worth![id].map((v) => (v === null ? "Not possible" : worth(v, result.unit!, result.currency))),
          }))}
        />
      )}
    </div>
  );
}

function Version({ v }: { v: ThesisVersion }) {
  return (
    <div className="space-y-5">
      <p className="text-sm text-muted">
        {v.version === 1 ? "Written" : "Updated"} {dayOf(v.made_at)}, stage: {v.stage_label}
        {v.price !== null && v.price_day && `. Price then ${price(v.price)}, close on ${calendarDate(v.price_day)}`}
        {v.horizon_label && `. Horizon: ${v.horizon_label.toLowerCase()}`}. Locked.
      </p>
      {v.change_note && (
        <div className="rounded-xl bg-ivory p-4">
          <h3 className="font-medium">What changed</h3>
          <Words>{v.change_note}</Words>
          {v.changed.map((c) => (
            <div key={c.field} className="mt-3">
              <p className="text-sm font-medium">{c.field}</p>
              {c.added.map((x) => <p key={`a${x}`} className="wrap-anywhere"><span className="text-sm text-muted">Now:</span> {x}</p>)}
              {c.removed.map((x) => <p key={`r${x}`} className="text-muted wrap-anywhere"><span className="text-sm">Before:</span> {x}</p>)}
            </div>
          ))}
        </div>
      )}
      <div className="text-lg"><Words>{v.summary}</Words></div>
      <div className="grid gap-6 sm:grid-cols-2">
        <PointList title="Evidence for" points={v.for} />
        <PointList title="Evidence against" points={v.against} />
      </div>
      <List title="What would prove me wrong" items={v.wrong_if} />
      <List title="What I expect the figures to show" items={v.expected} />
      <List title="Events that could matter" items={v.catalysts} />
      <List title="Open questions" items={v.questions} />
      {v.valuation && <Kept kept={v.valuation} />}
    </div>
  );
}

function Standing({ t }: { t: Thesis }) {
  const p = t.price;
  return (
    <Card title="Where it stands">
      <p className="text-xl"><VerdictLabel verdict={t.verdict} /></p>
      <p className="mt-1">{t.verdict.text}</p>
      <dl className="figures mt-5 flex flex-wrap gap-x-12 gap-y-4">
        <div>
          <dt className="text-sm text-muted">When you wrote it</dt>
          <dd className="font-serif text-3xl">{p.then === null ? "Unavailable" : price(p.then)}</dd>
          {p.then_day && <dd className="text-sm text-muted">Close on {calendarDate(p.then_day)}, Alpaca</dd>}
        </div>
        <div>
          <dt className="text-sm text-muted">Latest price</dt>
          <dd className="font-serif text-3xl">{p.now === null ? "Unavailable" : price(p.now)}</dd>
          {p.now_day && <dd className="text-sm text-muted">Close on {calendarDate(p.now_day)}, Alpaca</dd>}
        </div>
        <div>
          <dt className="text-sm text-muted">Since you wrote it</dt>
          <dd className="text-xl">{p.change === null ? "No newer price yet" : <Change percent={p.change * 100} />}</dd>
          {p.change !== null && <dd className="text-sm text-muted">Splits and dividends counted</dd>}
        </div>
      </dl>
      {t.price_note && <p className="mt-4 rounded-xl bg-ivory p-4">{t.price_note}</p>}
      <p className="mt-4 text-sm text-muted">
        {t.figures_to ? `Checked against reports up to the period ended ${calendarDate(t.figures_to)}.` : "No usable reports for this company yet."}{" "}
        For newer ones, open <Link to={`/companies/${t.company_id}`} className="underline underline-offset-4">{t.name}</Link> and check for updates.
      </p>
    </Card>
  );
}

const EVENTS: Record<string, [typeof Check, string, string]> = {
  written: [FilePen, "Written", "text-accent"],
  changed: [FilePen, "Updated", "text-accent"],
  assumption: [Plus, "Added", "text-muted"],
  held: [Check, "Held", "text-positive"],
  failed: [X, "Failed", "text-negative"],
  review: [MessageSquare, "Your answer", "text-gold"],
  journal: [BookOpen, "Journal", "text-accent"],
};

function Timeline({ events }: { events: Thesis["timeline"] }) {
  return (
    <Card title="Timeline" aside="Newest first">
      <ol className="divide-y divide-line">
        {events.map((e, i) => {
          const [Icon, word, color] = EVENTS[e.kind];
          return (
            <li key={i} className="flex flex-col gap-x-4 py-3 sm:flex-row">
              <span className="w-28 shrink-0 text-sm text-muted sm:pt-0.5">{calendarDate(e.at)}</span>
              <span className={`inline-flex w-32 shrink-0 items-center gap-1.5 self-start font-medium ${color}`}>
                <Icon size={18} aria-hidden />
                {word}
              </span>
              <span className="min-w-0 wrap-anywhere">{e.text}{e.url && <> <Out href={e.url}>Open source</Out></>}</span>
            </li>
          );
        })}
      </ol>
    </Card>
  );
}

export function ThesisPage({ id }: { id: string }) {
  const { data: t, error, reload, setData } = useApi<Thesis>(`theses/${id}`);
  const [writing, setWriting] = useState(false);
  const [shown, setShown] = useState<string | null>(null);
  if (!t) {
    return (
      <Page key="waiting" title="Thesis">
        {error ? <Problem message={error} onRetry={reload} /> : <Loading label="Opening the thesis…" />}
        <Link to="/research" className="underline underline-offset-4">All theses</Link>
      </Page>
    );
  }
  const version = t.versions.find((v) => String(v.version) === shown) ?? t.versions.at(-1)!;
  return (
    <Page key="ready" title={`${t.name} thesis`} intro={<Link to="/research" className="underline underline-offset-4">All theses</Link>}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center gap-3">
          <Badge>{t.stage_label}</Badge>
          {!writing && <Button onClick={() => setWriting(true)}>Write an update</Button>}
          {t.ticker && (
            <Link to={`/research?tab=journal&ticker=${t.ticker}&thesis=${t.id}`} className="inline-flex min-h-11 items-center px-2 underline underline-offset-4">
              Write a journal entry about it
            </Link>
          )}
        </div>
        {error && <Problem message={error} onRetry={reload} />}
        {writing && (
          <ThesisForm
            companyId={t.company_id}
            thesis={t}
            onCancel={() => setWriting(false)}
            onSaved={(next) => {
              setData(next);
              setShown(null);
              setWriting(false);
            }}
          />
        )}
        <Standing t={t} />
        <Assumptions thesis={t} onChange={setData} />
        <Card title="The thesis">
          {t.versions.length > 1 && (
            <div className="mb-4">
              <Toggle label="Version" value={String(version.version)} options={t.versions.map((v) => [String(v.version), v.version === 1 ? "As first written" : `Update ${v.version - 1}`] as const)} onChange={setShown} />
            </div>
          )}
          <Version v={version} />
        </Card>
        <Timeline events={t.timeline} />
      </div>
    </Page>
  );
}
