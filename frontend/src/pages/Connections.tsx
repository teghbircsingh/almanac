import { useEffect, useMemo, useRef, useState } from "react";
import { useSearchParams } from "react-router";
import {
  type ConnectionKind,
  type ConnectionMap,
  type Directory,
  type MapView,
  request,
  type SavedView,
  useApi,
} from "../api";
import { field } from "../components/data";
import { Toggle } from "../components/Toggle";
import { Button, Card, Loading, Page, Problem } from "../components/ui";
import { calendarDate } from "../format";
import { Graph, type Pick } from "../connections/Graph";
import { type Filters, visible } from "../connections/layout";
import { Panel } from "../connections/Panel";
import { Shapes, VIEWS, type View } from "../connections/Shapes";
import { ConnectionTable } from "../connections/Table";

const START = "nvda";
const NO_FILTERS: Filters = { hidden_types: [], direct_only: false, show_ended: true, sector: "", country: "" };

function useNarrow() {
  const query = "(max-width: 767px)";
  const [narrow, setNarrow] = useState(() => !!window.matchMedia?.(query).matches);
  useEffect(() => {
    const media = window.matchMedia?.(query);
    const update = () => setNarrow(media.matches);
    media?.addEventListener("change", update);
    return () => media?.removeEventListener("change", update);
  }, []);
  return narrow;
}

/** While the map fills the screen, nothing behind it can be reached by keyboard. */
function useOnlyThis(box: React.RefObject<HTMLElement | null>, on: boolean) {
  useEffect(() => {
    if (!on) return;
    const hidden: Element[] = [];
    for (let at: Element | null = box.current; at && at !== document.body; at = at.parentElement) {
      for (const other of at.parentElement?.children ?? []) {
        if (other !== at && !other.hasAttribute("inert")) hidden.push(other);
      }
    }
    for (const other of hidden) other.setAttribute("inert", "");
    document.body.style.overflow = "hidden";
    return () => {
      for (const other of hidden) other.removeAttribute("inert");
      document.body.style.overflow = "";
    };
  }, [on, box]);
}

function Search({ directory, onChoose }: { directory: Directory; onChoose: (key: string) => void }) {
  const [text, setText] = useState("");
  const wanted = text.trim().toLowerCase();
  const found = wanted
    ? directory.entities
        .filter((e) => e.name.toLowerCase().includes(wanted) || e.ticker?.toLowerCase().startsWith(wanted))
        .slice(0, 6)
    : [];
  const choose = (key: string) => {
    onChoose(key);
    setText("");
  };
  return (
    <form
      role="search"
      className="relative max-w-lg"
      onSubmit={(event) => {
        event.preventDefault();
        if (found[0]) choose(found[0].key);
      }}
    >
      <label className="block font-medium">
        Put a company at the center
        <input
          type="search"
          className={field}
          value={text}
          maxLength={60}
          autoComplete="off"
          spellCheck={false}
          placeholder="Name or ticker"
          onChange={(e) => setText(e.target.value)}
        />
      </label>
      {wanted && (
        <div className="absolute inset-x-0 z-20 mt-1 rounded-xl border border-control bg-card p-2">
          {found.length === 0 ? (
            <p className="px-3 py-2 text-muted">
              Not on the map yet. It covers {directory.entities.length} companies, each checked by hand.
            </p>
          ) : (
            <ul>
              {found.map((e) => (
                <li key={e.key}>
                  <button type="button" className="flex min-h-11 w-full items-center justify-between gap-4 rounded-lg px-3 text-left hover:bg-ivory" onClick={() => choose(e.key)}>
                    <span>
                      <span className="font-medium">{e.name}</span> <span className="text-muted">{e.ticker}</span>
                    </span>
                    <span className="text-sm text-muted">
                      {e.connections} {e.connections === 1 ? "connection" : "connections"}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </form>
  );
}

function Swatch({ kind }: { kind: ConnectionKind }) {
  return (
    <svg width="30" height="10" aria-hidden className="shrink-0">
      <line x1="1" y1="5" x2={kind.two_way ? 29 : 22} y2="5" className="stroke-current" strokeWidth="2" strokeDasharray={kind.direct ? undefined : "7 4"} />
      {!kind.two_way && <path d="M20,1 L29,5 L20,9 z" className="fill-current" />}
    </svg>
  );
}

function FilterBar(props: { map: ConnectionMap; filters: Filters; onChange: (next: Filters) => void }) {
  const { map, filters, onChange } = props;
  const present = map.kinds.filter((k) => map.links.some((l) => l.type === k.id));
  const options = (get: "sector" | "country") =>
    [...new Set(map.nodes.map((n) => n[get]).filter((x): x is string => !!x))].sort();
  const changed = JSON.stringify(filters) !== JSON.stringify(NO_FILTERS);
  const check = "flex min-h-11 items-center gap-2";
  return (
    <div className="space-y-2">
      <fieldset className="flex flex-wrap gap-2">
        <legend className="mb-1 text-sm text-muted">Types of connection. Select one to hide or show it.</legend>
        {present.map((k) => {
          const on = !filters.hidden_types.includes(k.id);
          return (
            <button
              key={k.id}
              type="button"
              aria-pressed={on}
              className={`inline-flex min-h-11 items-center gap-2 rounded-full border px-4 text-sm ${
                on ? "border-control bg-card" : "border-line text-muted line-through"
              }`}
              onClick={() =>
                onChange({
                  ...filters,
                  hidden_types: on ? [...filters.hidden_types, k.id] : filters.hidden_types.filter((t) => t !== k.id),
                })
              }
            >
              <Swatch kind={k} />
              {k.label}
            </button>
          );
        })}
      </fieldset>
      <div className="flex flex-wrap items-center gap-x-6 gap-y-1 text-sm">
        <label className={check}>
          <input type="checkbox" className="size-4 accent-accent" checked={filters.direct_only} onChange={(e) => onChange({ ...filters, direct_only: e.target.checked })} />
          Direct only
        </label>
        <label className={check}>
          <input type="checkbox" className="size-4 accent-accent" checked={filters.show_ended} onChange={(e) => onChange({ ...filters, show_ended: e.target.checked })} />
          Show ended
        </label>
        {(["sector", "country"] as const).map((name) => (
          <label key={name} className={check}>
            {name === "sector" ? "Industry" : "Country"}
            <select className="min-h-11 max-w-44 rounded-xl border border-control bg-card px-3" value={filters[name]} onChange={(e) => onChange({ ...filters, [name]: e.target.value })}>
              <option value="">All</option>
              {options(name).map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          </label>
        ))}
        {changed && (
          <button type="button" className="min-h-11 underline underline-offset-4" onClick={() => onChange(NO_FILTERS)}>
            Clear filters
          </button>
        )}
      </div>
    </div>
  );
}

function Views({ state, onOpen }: { state: () => MapView; onOpen: (view: MapView) => void }) {
  const views = useApi<SavedView[]>("connections/views");
  const [name, setName] = useState("");
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  async function change(action: () => Promise<SavedView[]>, done: string) {
    try {
      views.setData(await action());
      setMessage({ ok: true, text: done });
      return true;
    } catch (error) {
      setMessage({ ok: false, text: (error as Error).message });
      return false;
    }
  }
  return (
    <Card title="Saved maps" aside="On this Mac">
      <form
        className="flex max-w-lg flex-wrap items-end gap-4"
        onSubmit={async (event) => {
          event.preventDefault();
          const saved = await change(
            () => request("connections/views", "POST", { name, state: state() }),
            `Saved “${name.trim()}”.`,
          );
          if (saved) setName("");
        }}
      >
        <label className="block grow font-medium">
          Name for the current map
          <input className={field} value={name} maxLength={60} required onChange={(e) => setName(e.target.value)} />
        </label>
        <Button type="submit" disabled={!name.trim()}>Save</Button>
      </form>
      <p role="status" className={`mt-2 ${message?.ok ? "text-positive" : "text-negative"}`}>{message?.text}</p>
      {views.error && !views.data && <Problem message={views.error} onRetry={views.reload} />}
      <ul className="divide-y divide-line">
        {views.data?.map((v) => (
          <li key={v.id} className="flex items-center justify-between gap-4 py-1">
            <span className="min-w-0 truncate font-medium">{v.name}</span>
            <span className="flex shrink-0">
              <button type="button" aria-label={`Open ${v.name}`} className="min-h-11 px-3 text-sm underline underline-offset-4" onClick={() => onOpen(v.state)}>Open</button>
              <button type="button" aria-label={`Delete ${v.name}`} className="min-h-11 px-3 text-sm text-negative underline underline-offset-4" onClick={() => change(() => request(`connections/views/${v.id}`, "DELETE"), `Deleted “${v.name}”.`)}>Delete</button>
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function Connections() {
  const [params, setParams] = useSearchParams();
  const center = params.get("center") ?? START;
  const view = VIEWS.find(([id]) => id === params.get("view"))?.[0] ?? "network";
  const directory = useApi<Directory>("connections");
  const [opened, setOpened] = useState<string[]>([]);
  const [filters, setFilters] = useState(NO_FILTERS);
  const [spots, setSpots] = useState<MapView["spots"]>({});
  const [pick, setPick] = useState<Pick>(null);
  const [focusPanel, setFocusPanel] = useState(false);
  const [full, setFull] = useState(false);
  const narrow = useNarrow();
  const box = useRef<HTMLDivElement>(null);
  useOnlyThis(box, full);
  const query = new URLSearchParams({ center, opened: opened.join() });
  const loaded = useApi<ConnectionMap>(`connections/map?${query}`);
  const map = loaded.data;
  const shown = useMemo(() => (map ? visible(map, filters) : null), [map, filters]);

  const place = (key: string, next: View = view) =>
    setParams(next === "network" ? { center: key } : { center: key, view: next });
  function goTo(key: string) {
    setOpened([]);
    setSpots({});
    setPick(null);
    place(key);
  }
  function toggle(key: string) {
    setOpened((now) => (now.includes(key) ? now.filter((k) => k !== key) : [...now, key]));
  }
  function choose(next: Pick | ((now: Pick) => Pick), focus = false) {
    setFocusPanel(focus);
    setPick(next);
  }
  function openView(view: MapView) {
    const { center: middle, opened: open, spots: places, ...rest } = view;
    setOpened(open);
    setSpots(places);
    setFilters(rest);
    setPick(null);
    place(middle, "network");
    box.current?.scrollIntoView?.({ block: "center" });
  }

  const middle = map?.nodes.find((n) => n.key === map.center);
  const picked = pick && shown && (pick.kind === "link" ? shown.links : shown.nodes).some((x) => x.key === pick.key);
  return (
    <Page
      title="Connections"
      intro="Who supplies, buys from, owns and competes with whom. Every line comes from a document you can open."
    >
      <div className="space-y-6">
        {directory.error && !directory.data && <Problem message={directory.error} onRetry={directory.reload} />}
        {directory.data && <Search directory={directory.data} onChoose={goTo} />}
        <Toggle label="How to show the connections" value={view} options={VIEWS} onChange={(v) => place(center, v)} />
        {view !== "network" && (
          <Shapes key={`${center} ${view}`} center={center} view={view} checkedOn={directory.data?.checked_on} onCenter={goTo} />
        )}
        {view === "network" && loaded.error && !(map && map.center === center) && (
          <Problem message={loaded.error} onRetry={loaded.reload} />
        )}
        {view === "network" && !map && !loaded.error && <Loading label="Drawing the map…" />}
        {view === "network" && map && shown && (
          <>
            <div>
              <h2 className="text-2xl">Around {middle?.name}</h2>
              <p className="text-muted">
                {shown.links.length} {shown.links.length === 1 ? "connection" : "connections"} shown.
                {!narrow && " Suppliers are on the left, customers on the right, competitors below."}{" "}
                Select a card or a line to read about it.
              </p>
            </div>
            <FilterBar map={map} filters={filters} onChange={setFilters} />
            <div
              ref={box}
              onKeyDown={(event) => {
                if (event.key !== "Escape") return;
                if (pick) setPick(null);
                else setFull(false);
              }}
              className={
                full
                  ? "fixed inset-0 z-30 m-0! overflow-y-auto bg-cream md:overflow-hidden"
                  : "relative overflow-hidden rounded-card border border-line bg-cream"
              }
            >
              <div className={`relative ${full ? "h-dvh" : "h-[70vh] min-h-[480px] md:h-[700px]"}`}>
                <Graph
                  map={map}
                  nodes={shown.nodes}
                  links={shown.links}
                  narrow={narrow}
                  full={full}
                  spots={spots}
                  pick={pick}
                  onPick={choose}
                  onMove={(moved) => setSpots((now) => ({ ...now, ...moved }))}
                  onResetSpots={() => setSpots({})}
                  onToggle={toggle}
                  onFull={() => setFull(!full)}
                />
              </div>
              {pick && picked && (
                <Panel
                  pick={pick}
                  map={map}
                  links={shown.links}
                  focus={focusPanel}
                  onClose={() => setPick(null)}
                  onPick={(next) => choose(next, true)}
                  onCenter={goTo}
                  onToggle={toggle}
                />
              )}
              <p role="status" className="sr-only">
                {pick && picked ? "The explanation is open after the map." : ""}
              </p>
            </div>
            <div className="space-y-1 text-sm text-muted">
              <p>
                Solid lines are direct dealings. Long dashes are indirect, such as competition. Short
                gold dots have ended. Arrows point to whoever receives the goods, the license or the
                money. Thicker lines mean a larger disclosed share of revenue or purchases, and thin
                lines often mean no figure was given.
              </p>
              {map.left_out > 0 && (
                <p>{map.left_out} more did not fit. The map shows at most {map.most} at once.</p>
              )}
              <p>
                From annual reports filed with the SEC
                {directory.data?.checked_on && `, checked on ${calendarDate(directory.data.checked_on)}`}. A
                missing line does not mean there is no relationship: most companies do not name their
                customers or suppliers.
              </p>
            </div>
            <Card title="The same map as a table">
              {shown.links.length ? (
                <ConnectionTable
                  map={map}
                  links={shown.links}
                  picked={pick?.kind === "link" ? pick.key : undefined}
                  onExplain={(key) => choose({ kind: "link", key }, true)}
                />
              ) : (
                <p>
                  {map.links.length ? "No connection passes these filters." : "No defensible connection found."}
                </p>
              )}
            </Card>
            <Views
              state={() => ({ center: map.center, opened, spots, ...filters })}
              onOpen={openView}
            />
          </>
        )}
      </div>
    </Page>
  );
}
