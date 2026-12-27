import { Check as Tick, CircleHelp, X } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";
import { type Check, type Gap, type OutlookData, type PricePosition, useApi } from "../api";
import { calendarDate, percent, price } from "../format";
import { Explain } from "./Explain";
import { Card, Change, Loading, Problem } from "./ui";

const LEANS = {
  buy: ["Leans buy", "If you own it: the rules see no reason to sell."],
  hold: ["Leans hold", "If you do not own it, read this as wait."],
  sell: ["Leans sell", "If you do not own it, read this as stay away."],
} as const;

function Answer({ passed }: { passed: boolean | null }) {
  const [Icon, word, color] =
    passed === null
      ? ([CircleHelp, "Unknown", "text-muted"] as const)
      : passed
        ? ([Tick, "Yes", "text-positive"] as const)
        : ([X, "No", "text-negative"] as const);
  return (
    <span className={`inline-flex w-24 shrink-0 items-center gap-1.5 font-medium ${color}`}>
      <Icon size={18} aria-hidden />
      {word}
    </span>
  );
}

function Checks({ checks }: { checks: Check[] }) {
  return (
    <ul className="divide-y divide-line">
      {checks.map((c) => (
        <li key={c.id} className="flex flex-col gap-x-4 py-3 sm:flex-row">
          <Answer passed={c.passed} />
          <div className="min-w-0">
            <p>
              <b className="font-medium">{c.title}.</b> {c.rule}.
            </p>
            <p className="text-muted">
              {c.found}{" "}
              <span className="text-sm">
                {c.sources.map((s) => (
                  <span key={s.label}>
                    {s.url ? (
                      <a href={s.url} target="_blank" rel="noreferrer" className="underline underline-offset-4">
                        {s.label}
                      </a>
                    ) : (
                      s.label
                    )}
                    , {calendarDate(s.filed_on)}.
                  </span>
                ))}
              </span>
            </p>
          </div>
        </li>
      ))}
    </ul>
  );
}

/** Today's price on a line with our three cases. The same numbers are in the list below it. */
function PriceLine({ at }: { at: PricePosition }) {
  if (!at.price || at.bear === null || at.base === null || at.bull === null) return null;
  const top = Math.max(at.bull, at.price.close) * 1.08;
  const x = (value: number) => (Math.max(value, 0) / top) * 100;
  const marks = [
    ["Bear", at.bear],
    ["Base", at.base],
    ["Bull", at.bull],
  ] as const;
  return (
    <figure className="my-5">
      <div aria-hidden className="relative h-16">
        <div className="absolute inset-x-0 top-8 h-2 rounded-full bg-ivory" />
        <div className="absolute top-8 h-2 bg-gold-soft" style={{ left: `${x(at.bear)}%`, width: `${x(at.bull) - x(at.bear)}%` }} />
        {marks.map(([name, value]) => (
          <div key={name} className="absolute top-7 h-4 w-0.5 bg-gold" style={{ left: `${x(value)}%` }} />
        ))}
        <div className="absolute top-0 -translate-x-1/2 whitespace-nowrap text-sm font-semibold" style={{ left: `${Math.min(Math.max(x(at.price.close), 8), 92)}%` }}>
          Today
        </div>
        <div className="absolute top-6 h-6 w-1 -translate-x-1/2 rounded bg-accent" style={{ left: `${x(at.price.close)}%` }} />
      </div>
      <figcaption>
        <dl className="figures flex flex-wrap gap-x-8 gap-y-1">
          {[...marks.map(([n, v]) => [`${n} case`, v] as const), ["Price today", at.price.close] as const].map(
            ([name, value]) => (
              <div key={name} className="flex gap-2">
                <dt className="text-muted">{name}</dt>
                <dd className="font-medium">{value < 0 ? "Below zero" : price(value)}</dd>
              </div>
            ),
          )}
        </dl>
      </figcaption>
    </figure>
  );
}

function List({ title, items, empty }: { title: string; items: string[]; empty: string }) {
  return (
    <div>
      <h3 className="font-medium">{title}</h3>
      {items.length ? (
        <ul className="list-disc space-y-1 pl-5">
          {items.map((x) => (
            <li key={x}>{x}</li>
          ))}
        </ul>
      ) : (
        <p className="text-muted">{empty}</p>
      )}
    </div>
  );
}

function Rating(props: { title: ReactNode; rating: string; lean?: string; note: string }) {
  return (
    <section className="rounded-card border border-line bg-card p-6">
      <h2 className="text-sm text-muted">{props.title}</h2>
      <p className="font-serif text-3xl leading-tight">{props.lean ?? props.rating}</p>
      {props.lean && <p className="mt-1 font-medium">{props.rating}</p>}
      <p className="mt-2 text-muted">{props.note}</p>
    </section>
  );
}

function Tested({ tested }: { tested: OutlookData["tested"] }) {
  const cell = "py-2 pl-4 text-right";
  const change = (gap: Gap) => (
    <td className={cell}>
      {gap.ahead < 0 ? "−" : "+"}
      {Math.abs(gap.ahead * 100).toFixed(1)} points
      <span className="block text-sm text-muted">
        ahead {gap.won} of {gap.of} times
      </span>
    </td>
  );
  return (
    <Card title={tested.title}>
      <p>{tested.verdict}</p>
      <p className="mt-2 text-muted">
        The table shows how far each group finished ahead (+) or behind (−) owning every company equally
        from the same day.
      </p>
      <div className="-mx-6 mt-4 overflow-x-auto px-6" tabIndex={0} role="region" aria-label="Results on past data">
        <table className="figures w-full min-w-[560px]">
          <thead>
            <tr className="border-b border-line text-sm text-muted">
              <th className="py-2 text-left font-medium">Long-term rating</th>
              <th className={`${cell} font-medium`}>Times given</th>
              <th className={`${cell} font-medium`}>Next year</th>
              <th className={`${cell} font-medium`}>Next 3 years</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {tested.long.map((r) => (
              <tr key={r.label}>
                <th scope="row" className="py-2 text-left font-normal">{r.label}</th>
                <td className={cell}>{r.count.toLocaleString("en-US")}</td>
                {change(r.one_year)}
                {change(r.three_years)}
              </tr>
            ))}
          </tbody>
          <thead>
            <tr className="border-b border-line text-sm text-muted">
              <th className="pb-2 pt-6 text-left font-medium">Short-term rating</th>
              <th className={`${cell} pt-6 font-medium`}>Times given</th>
              <th className={`${cell} pt-6 font-medium`}>Next 3 months</th>
              <th />
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {tested.short.map((r) => (
              <tr key={r.label}>
                <th scope="row" className="py-2 text-left font-normal">{r.label}</th>
                <td className={cell}>{r.count.toLocaleString("en-US")}</td>
                {change(r.three_months)}
                <td />
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="mt-4 text-sm text-muted">
        <List title="Read this with care" items={tested.limits} empty="" />
      </div>
    </Card>
  );
}

export function Outlook({ companyId }: { companyId: number }) {
  const { data, error, reload } = useApi<OutlookData>(`companies/${companyId}/outlook`);
  if (!data) {
    return error ? <Problem message={error} onRetry={reload} /> : <Loading label="Working out the outlook…" />;
  }
  const { long, short, labels } = data;
  const lean = long.lean && LEANS[long.lean];
  const passed = long.checks.filter((c) => c.passed).length;
  const known = long.checks.filter((c) => c.passed !== null).length;
  return (
    <div className="space-y-6">
      <div className="grid gap-6 md:grid-cols-2">
        <Rating
          title={<Explain id="outlook_long">Long term, 3 years or more</Explain>}
          lean={lean?.[0]}
          rating={labels[long.rating]}
          note={lean ? lean[1] : (long.missing ?? "")}
        />
        <Rating
          title={<Explain id="outlook_short">Short term, 1 to 6 months</Explain>}
          rating={labels[short.rating]}
          note={
            short.rating === "insufficient"
              ? "One of the three signs is unknown."
              : "A description, not a forecast. In our test on past data it did not predict the next three months, so it never says buy or sell."
          }
        />
      </div>
      <p className="text-muted">
        Fixed rules give these ratings from stored figures, not AI. They are a starting point for your
        own research, not personal advice: they know nothing about your money or plans.
        {data.price_on && ` Price from ${calendarDate(data.price_on)}.`}
        {data.figures_to && ` Latest balance sheet ${calendarDate(data.figures_to)}.`}
      </p>
      {data.old_price && (
        <p role="note" className="rounded-card border border-line bg-ivory px-5 py-4 text-gold">
          <b>Check this:</b> the price is more than two weeks old. Check for updates before relying on
          this page.
        </p>
      )}
      {long.checks.length > 0 && (
        <Card title="Is it a good business?" aside={`${passed} of ${known} known checks passed`}>
          {long.business && (
            <p>
              The rules call it <b className="font-semibold">{long.business}</b>.
            </p>
          )}
          <Checks checks={long.checks} />
        </Card>
      )}
      {long.price && (
        <Card title="Is the price reasonable?" aside={long.price.position ? `Counts as ${long.price.position}` : "Unknown"}>
          <p>{long.price.found}</p>
          <PriceLine at={long.price} />
          <p className="text-muted">
            Our cases are cautious, so many good companies look expensive here. See how they are made under{" "}
            <Link to="?tab=valuation" className="underline underline-offset-4">Valuation</Link>. Changes
            you try there do not affect this rating.
          </p>
        </Card>
      )}
      {long.lean && (
        <Card title="The case for and against">
          <div className="grid gap-6 md:grid-cols-2">
            <List title="For" items={long.for} empty="No check speaks for it." />
            <List title="Against" items={long.against} empty="No check speaks against it. That does not mean nothing does." />
            <List title="What would change the rating" items={long.changes} empty="" />
            <List title="Why waiting is reasonable" items={long.wait ? [long.wait] : []} empty="" />
          </div>
        </Card>
      )}
      <Card title="Short-term signs" aside="Three yes is favorable, three no is unfavorable">
        <Checks checks={short.checks} />
        {short.swing !== null && (
          <p className="mt-2">
            <Explain id="monthly_swing">Normal monthly swing</Explain>: about {percent(short.swing)} up or
            down. A move of that size says little.
          </p>
        )}
      </Card>
      <Tested tested={data.tested} />
      <Card title="Ratings kept so far" aside="They cannot be edited">
        {data.past.length === 0 ? (
          <p className="text-muted">
            None yet. Almanac keeps one each time you check for updates and there is a new price.
          </p>
        ) : (
          <div className="-mx-6 overflow-x-auto px-6" tabIndex={0} role="region" aria-label="Ratings kept so far">
            <table className="figures w-full min-w-[620px] text-left">
              <thead>
                <tr className="border-b border-line text-sm text-muted">
                  {["Price day", "Price", "Long term", "Short term", "Return since"].map((h) => (
                    <th key={h} scope="col" className="py-2 pr-4 font-medium">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {data.past.map((r) => (
                  <tr key={r.price_day}>
                    <td className="py-2 pr-4">{calendarDate(r.price_day)}</td>
                    <td className="py-2 pr-4">{price(r.price)}</td>
                    <td className="py-2 pr-4">
                      {labels[r.long_term]}
                      {r.lean && <span className="text-muted">, leans {r.lean}</span>}
                    </td>
                    <td className="py-2 pr-4">{labels[r.short_term]}</td>
                    <td className="py-2 pr-4">
                      {r.since === null ? <span className="text-muted">Too early</span> : <Change percent={r.since * 100} />}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
