import { Link } from "react-router";
import { type Portfolio, type PortfolioView, type RiskData, useApi } from "../api";
import { Badge, Card, Change, Loading, Problem } from "../components/ui";
import { calendarDate } from "../format";
import { CheckList } from "./Health";
import { gain, KINDS, money } from "./words";

const button = "inline-flex min-h-11 items-center rounded-full border border-control px-5 text-sm font-medium transition-colors hover:bg-ivory";

function Shown({ saved }: { saved: Portfolio }) {
  const view = useApi<PortfolioView>(`portfolios/${saved.id}`);
  const risk = useApi<RiskData>(`portfolios/${saved.id}/risk`);
  if (view.error && !view.data) return <Problem message={view.error} onRetry={view.reload} />;
  if (!view.data) return <Loading label="Adding up your entries…" />;
  const { totals: t, performance: p, problem } = view.data;
  const watch = risk.data?.ready ? risk.data.health.filter((c) => c.tone === "watch") : [];
  return (
    <>
      <p className="mb-3 flex flex-wrap items-center gap-3">{saved.name} <Badge tone={saved.kind === "actual" ? "good" : "warn"}>{KINDS[saved.kind][0]}</Badge></p>
      {!t || !p ? (
        <p>{problem ?? "Nothing entered yet."}</p>
      ) : (
        <dl className="figures flex flex-wrap gap-x-12 gap-y-4">
          <div>
            <dt className="text-sm text-muted">Total value</dt>
            <dd className="font-serif text-4xl">{t.value === null ? "Unavailable" : money(t.value)}</dd>
            {t.value === null && <dd className="text-sm text-muted">No price for {t.missing.join(", ")}.</dd>}
          </div>
          {p.latest_day && (
            <div>
              <dt className="text-sm text-muted">On {calendarDate(p.latest_day.day)}</dt>
              <dd className="text-xl">{gain(p.latest_day.change)} {p.latest_day.percent !== null && <Change percent={p.latest_day.percent * 100} />}</dd>
            </div>
          )}
          <div>
            <dt className="text-sm text-muted">The investments, deposits left out</dt>
            <dd className="text-xl">{p.time ? <Change percent={p.time.total * 100} /> : "Unavailable"}</dd>
            {p.time && <dd className="text-sm text-muted">Since {calendarDate(p.time.from)}</dd>}
          </div>
        </dl>
      )}
      {watch.length > 0 && (
        <div className="mt-6 border-t border-line pt-4">
          <h3 className="font-medium">Worth watching</h3>
          <CheckList checks={watch.slice(0, 3)} rules={false} />
        </div>
      )}
      {risk.error && <p className="mt-4 text-muted">The health checks could not be loaded.</p>}
      <Link to={`/portfolio/${saved.id}`} className={`${button} mt-4`}>{watch.length > 3 ? `Open portfolio and see ${watch.length - 3} more` : "Open portfolio"}</Link>
    </>
  );
}

/** Real money first. A hypothetical portfolio is shown only when there is no real one, and says so. */
export function HomePortfolio() {
  const list = useApi<Portfolio[]>("portfolios");
  const open = list.data?.filter((p) => !p.archived_at) ?? [];
  const chosen = open.find((p) => p.kind === "actual") ?? open[0];
  return (
    <Card title="Your portfolio">
      {list.error && !list.data ? (
        <Problem message={list.error} onRetry={list.reload} />
      ) : !list.data ? (
        <Loading label="Loading your portfolios…" />
      ) : chosen ? (
        <Shown key={chosen.id} saved={chosen} />
      ) : (
        <>
          <p className="text-muted">Nothing here yet. Add your trades, or a made-up portfolio to practice with. It stays on this Mac.</p>
          <Link to="/portfolio" className={`${button} mt-4`}>Create a portfolio</Link>
        </>
      )}
    </Card>
  );
}
