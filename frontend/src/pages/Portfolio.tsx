import { ChartPie } from "lucide-react";
import { type FormEvent, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { type Portfolio as Saved, type PortfolioKind, type PortfolioView, type Ratings, type RiskData, request, useApi } from "../api";
import { field } from "../components/data";
import { Dialog } from "../components/Dialog";
import { ExplainProvider } from "../components/Explain";
import { Toggle } from "../components/Toggle";
import { Badge, Button, Card, EmptyState, Loading, Page, Problem } from "../components/ui";
import { calendarDate } from "../format";
import { Entries } from "../portfolio/Entries";
import { EntryDialog } from "../portfolio/EntryDialog";
import { ImportFile } from "../portfolio/ImportFile";
import { Overview } from "../portfolio/Overview";
import { Risk } from "../portfolio/Risk";
import { SameBet } from "../portfolio/SameBet";
import { KINDS } from "../portfolio/words";

const INTRO = "What you own and how it's doing. Your shares and amounts stay on this Mac.";

function CashChoice({ checked }: { checked: boolean }) {
  return (
    <label className="flex gap-3">
      <input type="checkbox" name="tracks_cash" defaultChecked={checked} className="mt-1 size-5 shrink-0 accent-accent" />
      <span>
        <span className="font-medium">Follow cash</span>
        <span className="block text-sm text-muted">
          Keep this on if you will enter deposits and withdrawals. Turn it off if you only know your trades: each purchase then
          counts as money put in.
        </span>
      </span>
    </label>
  );
}

function NewPortfolio({ onMade }: { onMade: (made: Saved) => void }) {
  const [problem, setProblem] = useState<string | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    try {
      onMade(
        await request<Saved>("portfolios", "POST", {
          name: form.get("name"),
          kind: form.get("kind"),
          tracks_cash: form.has("tracks_cash"),
        }),
      );
    } catch (error) {
      setProblem((error as Error).message);
    }
  }
  return (
    <form onSubmit={submit} className="max-w-lg space-y-5">
      <label className="block font-medium">
        Name
        <input name="name" className={field} required maxLength={60} autoComplete="off" />
      </label>
      <fieldset>
        <legend className="font-medium">Kind</legend>
        {(Object.keys(KINDS) as PortfolioKind[]).map((kind) => (
          <label key={kind} className="flex min-h-11 items-center gap-3">
            <input type="radio" name="kind" value={kind} defaultChecked={kind === "actual"} className="size-5 shrink-0 accent-accent" />
            <span>{KINDS[kind][0]} <span className="text-sm text-muted">{KINDS[kind][1]}</span></span>
          </label>
        ))}
        <p className="text-sm text-muted">This cannot be changed later.</p>
      </fieldset>
      <CashChoice checked />
      {problem && <p role="alert" className="text-negative">{problem}</p>}
      <Button type="submit">Create portfolio</Button>
    </form>
  );
}

function Edit(props: { saved: Saved; onClose: () => void; onChanged: () => void; onDeleted: () => void }) {
  const { saved } = props;
  const [problem, setProblem] = useState<string | null>(null);
  async function act(run: () => Promise<unknown>, done: () => void) {
    try {
      await run();
      done();
      props.onClose();
    } catch (error) {
      setProblem((error as Error).message);
    }
  }
  const change = (body: object) => act(() => request(`portfolios/${saved.id}`, "PUT", body), props.onChanged);
  return (
    <Dialog title="Portfolio settings" onClose={props.onClose}>
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          const form = new FormData(event.currentTarget);
          void change({ name: form.get("name"), tracks_cash: form.has("tracks_cash") });
        }}
      >
        <label className="block font-medium">
          Name
          <input name="name" className={field} required maxLength={60} defaultValue={saved.name} autoComplete="off" />
        </label>
        <CashChoice checked={saved.tracks_cash} />
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit">Save</Button>
          <Button tone="quiet" onClick={() => change({ archived: !saved.archived_at })}>{saved.archived_at ? "Bring back" : "Archive"}</Button>
          {saved.entries === 0 && (
            <Button tone="quiet" onClick={() => act(() => request(`portfolios/${saved.id}`, "DELETE"), props.onDeleted)}>Delete</Button>
          )}
        </div>
      </form>
    </Dialog>
  );
}

type Tab = "overview" | "risk" | "same" | "entries" | "import";

function One({ id, onListChanged, onDeleted }: { id: number; onListChanged: () => void; onDeleted: () => void }) {
  const { data, error, reload, setData } = useApi<PortfolioView>(`portfolios/${id}`);
  const risk = useApi<RiskData>(`portfolios/${id}/risk`);
  const ratings = useApi<Ratings>(`portfolios/${id}/ratings`);
  const [tab, setTab] = useState<Tab>("overview");
  const [dialog, setDialog] = useState<"add" | "edit" | null>(null);
  const [busy, setBusy] = useState(false);
  const [prices, setPrices] = useState<{ ok: boolean; text: string } | null>(null);

  function show(view: PortfolioView) {
    setData(view);
    void risk.reload();
    void ratings.reload();
  }
  function changed(view: PortfolioView) {
    show(view);
    onListChanged();
  }
  async function getPrices() {
    setBusy(true);
    setPrices(null);
    try {
      const found = await request<{ loaded: number; problems: string[]; view: PortfolioView }>(`portfolios/${id}/prices`, "POST");
      show(found.view);
      setPrices({ ok: found.problems.length === 0, text: found.problems.length ? found.problems.join(" ") : "Prices are up to date." });
    } catch (problem) {
      setPrices({ ok: false, text: (problem as Error).message });
    } finally {
      setBusy(false);
    }
  }

  if (error && !data) return <Problem message={error} onRetry={reload} />;
  if (!data) return <Loading label="Adding up your entries…" />;
  const empty = data.entries.length === 0;
  const behind = data.holdings.some((h) => !h.price || (h.old_price && h.price.source !== "Typed by you"));
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <Badge tone={data.portfolio.kind === "actual" ? "good" : "warn"}>{KINDS[data.portfolio.kind][0]}</Badge>
        {data.portfolio.archived_at && <Badge>Archived</Badge>}
        <Button onClick={() => setDialog("add")}>Add an entry</Button>
        <Button tone="quiet" onClick={() => setDialog("edit")}>Settings</Button>
      </div>
      {error && <Problem message={error} onRetry={reload} />}
      <Toggle label="Section" value={tab} options={[["overview", "Overview"], ["risk", "Risk and market"], ["same", "Same bet?"], ["entries", "Entries"], ["import", "Import a file"]]} onChange={setTab} />
      {(tab === "overview" || tab === "risk" || tab === "same") &&
        (empty ? (
          <EmptyState icon={ChartPie} title="Nothing entered yet">
            <p>Start with a deposit and a purchase, or import a file from your broker. Nothing you enter leaves this Mac.</p>
            <div className="mt-4"><Button tone="quiet" onClick={() => setTab("import")}>Import a file</Button></div>
          </EmptyState>
        ) : data.problem ? (
          <Card title="The entries do not add up">
            <p role="alert">{data.problem}</p>
            <div className="mt-4"><Button tone="quiet" onClick={() => setTab("entries")}>See the entries</Button></div>
          </Card>
        ) : tab === "same" ? (
          <SameBet portfolio={id} tracksCash={data.portfolio.tracks_cash} onOpened={risk.reload} />
        ) : tab === "risk" ? (
          risk.error ? (
            <Problem message={risk.error} onRetry={risk.reload} />
          ) : risk.data?.ready ? (
            <Risk portfolio={id} data={risk.data} reload={risk.reload} />
          ) : (
            <Loading label="Working out the risk figures…" />
          )
        ) : (
          <Overview
            view={data}
            risk={risk.data}
            riskError={risk.error}
            ratings={ratings.data}
            ratingsError={ratings.error}
            onChange={show}
            prices={
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                <Button tone={behind ? "primary" : "quiet"} disabled={busy} onClick={getPrices}>{busy ? "Getting prices…" : "Get latest prices"}</Button>
                <p className="min-w-0 basis-64 grow text-sm text-muted">
                  Newest finished trading day: {calendarDate(data.expected_day)}. This sends the ticker names to Alpaca, never your
                  shares or amounts.
                </p>
                <p role="status" className={prices?.ok ? "text-positive" : "text-negative"}>{prices?.text}</p>
              </div>
            }
          />
        ))}
      {tab === "entries" && <Entries view={data} onChange={changed} />}
      {tab === "import" && (
        <ImportFile
          view={data}
          onDone={(view) => {
            changed(view);
            setTab("overview");
          }}
        />
      )}
      {dialog === "add" && <EntryDialog portfolio={id} tracksCash={data.portfolio.tracks_cash} onClose={() => setDialog(null)} onSaved={changed} />}
      {dialog === "edit" && (
        <Edit
          saved={data.portfolio}
          onClose={() => setDialog(null)}
          onDeleted={onDeleted}
          onChanged={() => {
            void reload();
            void risk.reload();
            onListChanged();
          }}
        />
      )}
    </div>
  );
}

export function Portfolio() {
  const { id } = useParams();
  const go = useNavigate();
  const list = useApi<Saved[]>("portfolios");
  const [adding, setAdding] = useState(false);
  const chosen = list.data?.find((p) => (id ? p.id === Number(id) : !p.archived_at)) ?? (id ? undefined : list.data?.[0]);

  async function made(portfolio: Saved) {
    await list.reload();
    setAdding(false);
    go(`/portfolio/${portfolio.id}`);
  }

  return (
    <ExplainProvider>
      <Page title="Portfolio" intro={INTRO}>
        {list.error && !list.data && <Problem message={list.error} onRetry={list.reload} />}
        {!list.error && !list.data && <Loading label="Loading your portfolios…" />}
        {list.data?.length === 0 && (
          <Card title="Create your first portfolio">
            <NewPortfolio onMade={made} />
          </Card>
        )}
        {!!list.data?.length && (
          <>
            <div className="mb-6 flex flex-wrap items-end gap-3">
              <label className="block min-w-0 basis-72 font-medium">
                Showing
                <select className={field} value={chosen?.id ?? ""} onChange={(e) => go(`/portfolio/${e.target.value}`)}>
                  {!chosen && <option value="">Choose a portfolio</option>}
                  {list.data.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({KINDS[p.kind][0]}{p.archived_at ? ", archived" : ""})
                    </option>
                  ))}
                </select>
              </label>
              <Button tone="quiet" onClick={() => setAdding(true)}>New portfolio</Button>
            </div>
            {chosen ? (
              <One
                key={chosen.id}
                id={chosen.id}
                onListChanged={list.reload}
                onDeleted={() => {
                  void list.reload();
                  go("/portfolio");
                }}
              />
            ) : (
              <p>That portfolio does not exist.</p>
            )}
          </>
        )}
        {adding && (
          <Dialog title="New portfolio" onClose={() => setAdding(false)}>
            <NewPortfolio onMade={made} />
          </Dialog>
        )}
      </Page>
    </ExplainProvider>
  );
}
