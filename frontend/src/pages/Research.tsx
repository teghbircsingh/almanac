import { BookOpen } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";
import { type Company, type ThesisRow, useApi } from "../api";
import { field } from "../components/data";
import { Explain, ExplainProvider } from "../components/Explain";
import { Toggle } from "../components/Toggle";
import { Badge, Button, Change, EmptyState, Loading, Page, Problem } from "../components/ui";
import { dayOf } from "../format";
import { DecisionPage } from "../research/DecisionPage";
import { Journal } from "../research/Journal";
import { Lessons } from "../research/Lessons";
import { ThesisForm } from "../research/ThesisForm";
import { ThesisPage } from "../research/ThesisPage";
import { Watchlist } from "../research/Watchlist";
import { VerdictLabel } from "../research/words";

/** One line per thesis, also used on the company page. */
export function ThesisList({ rows }: { rows: ThesisRow[] }) {
  return (
    <ul className="divide-y divide-line border-y border-line">
      {rows.map((t) => (
        <li key={t.id} className="py-4">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <Link to={`/research/theses/${t.id}`} className="text-lg font-medium underline underline-offset-4">{t.name}</Link>
            <Badge>{t.stage_label}</Badge>
            <VerdictLabel verdict={t.verdict} />
          </div>
          <p className="line-clamp-2 wrap-anywhere">{t.summary}</p>
          <p className="figures flex flex-wrap items-center gap-x-2 text-sm text-muted">
            Written {dayOf(t.created_at)}. {t.statuses.length} {t.statuses.length === 1 ? "assumption" : "assumptions"}.
            {t.price.change !== null && <>Price since: <Change percent={t.price.change * 100} /></>}
          </p>
        </li>
      ))}
    </ul>
  );
}

function Theses() {
  const go = useNavigate();
  const [search] = useSearchParams();
  const list = useApi<ThesisRow[]>("theses");
  const companies = useApi<Company[]>("companies");
  const [chosen, setChosen] = useState(search.get("company") ?? "");
  const [writing, setWriting] = useState(search.has("company"));
  if (list.error && !list.data) return <Problem message={list.error} onRetry={list.reload} />;
  if (!list.data) return <Loading label="Checking your theses against the latest reports…" />;
  const known = companies.data?.filter((c) => c.ticker) ?? [];
  return (
    <div className="space-y-6">
      {!writing && <Button onClick={() => setWriting(true)}>Write a thesis</Button>}
      {writing && (
        <>
          <label className="block max-w-md font-medium">
            Company
            <select className={field} value={chosen} onChange={(e) => setChosen(e.target.value)}>
              <option value="">Choose a company</option>
              {known.map((c) => <option key={c.id} value={c.id}>{c.name} ({c.ticker})</option>)}
            </select>
            <span className="text-sm font-normal text-muted">Only companies you have downloaded, so there are figures to check against.</span>
          </label>
          {companies.error && <Problem message={companies.error} onRetry={companies.reload} />}
          {companies.data && known.length === 0 && <p><Link to="/companies" className="underline underline-offset-4">Download a company first</Link></p>}
          {chosen ? (
            <ThesisForm key={chosen} companyId={Number(chosen)} onCancel={() => setWriting(false)} onSaved={(t) => go(`/research/theses/${t.id}`)} />
          ) : (
            <Button tone="quiet" onClick={() => setWriting(false)}>Cancel</Button>
          )}
        </>
      )}
      {list.data.length > 0 && <ThesisList rows={list.data} />}
      {list.data.length === 0 && !writing && (
        <EmptyState icon={BookOpen} title="No theses yet">
          <p>A thesis is your reason to own a share, or not to, written down before you know how it ends. Almanac keeps it exactly as you wrote it and checks it against each new report.</p>
          <Explain id="thesis">What makes a good one</Explain>
        </EmptyState>
      )}
    </div>
  );
}

const TABS = [["theses", "Theses"], ["journal", "Journal"], ["watchlist", "Paper watchlist"], ["lessons", "Lessons"]] as const;

export function Research() {
  const { id, entry } = useParams();
  const [search, setSearch] = useSearchParams();
  if (id) return <ExplainProvider><ThesisPage key={id} id={id} /></ExplainProvider>;
  if (entry) return <ExplainProvider><DecisionPage key={entry} id={entry} /></ExplainProvider>;
  const tab = TABS.find(([name]) => name === search.get("tab"))?.[0] ?? "theses";
  return (
    <ExplainProvider>
      <Page title="Research" intro="Your reasons, kept as you wrote them, and what has happened since.">
        <div className="mb-6">
          <Toggle label="Section" value={tab} options={TABS} onChange={(next) => setSearch(next === "theses" ? {} : { tab: next })} />
        </div>
        {tab === "journal" ? <Journal /> : tab === "watchlist" ? <Watchlist /> : tab === "lessons" ? <Lessons /> : <Theses />}
        <p className="mt-10 text-sm text-muted">Written memos and a track record of predictions are planned for later. They are not built yet.</p>
      </Page>
    </ExplainProvider>
  );
}
