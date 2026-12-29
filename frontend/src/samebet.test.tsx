import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import type { Connection, ConnectionMap, MapEntity, OverlapReady, TryResult } from "./api";
import { placeHeld } from "./connections/layout";
import { PortfolioMap } from "./connections/PortfolioMap";
import { SameBet } from "./portfolio/SameBet";

// Made-up companies and funds only.
const node = (key: string, name: string, distance: number): MapEntity => ({ key, name, ticker: null, kind: "company", country: null, sector: null, note: null, cik: null, company_id: null, distance, parent: null, open: false, hidden: 0 }) as MapEntity;
const line = (from: string, to: string) =>
  ({ key: `${from}-${to}`, from, to, type: "supplies", two_way: false, direct: true, active: true, summary: "Named in a report.", amount: null, evidence: [{ url: "https://www.sec.gov/y", document: "Example 10-K", filed_on: "2026-02-01" }] }) as unknown as Connection;
const map = {
  center: "", nodes: [node("a", "Alpha", 0), node("b", "Beta", 0), node("m", "Maker", 1), node("c", "Client", 1)],
  links: [line("m", "a"), line("m", "b"), line("a", "c"), line("b", "c")],
  kinds: [{ id: "supplies", label: "Supplies" }],
} as unknown as ConnectionMap;
const report = { name: "Example Fund", period_end: "2026-09-30", filed_on: "2026-11-27", url: "https://www.sec.gov/x", shares: 40, old: false };
const data: OverlapReady = {
  ready: true, missing: null, opened: true, closed: ["FUNDY"],
  holdings: [
    { ticker: "ALP", weight: 0.4, state: "company", problem: null, report: null },
    { ticker: "FUNDX", weight: 0.4, state: "fund", problem: null, report },
    { ticker: "FUNDY", weight: 0.2, state: "closed", problem: null, report: null },
  ],
  companies: [{ key: "1", name: "Alpha", ticker: "ALP", company_id: null, matched: true, weight: 0.48, direct: 0.4, routes: [{ ticker: "ALP", weight: 0.4, share: 1, fund: false }, { ticker: "FUNDX", weight: 0.08, share: 0.2, fund: true }] }],
  company_count: 41, in_companies: 0.8, parts: [{ id: "closed", name: "Not opened", weight: 0.2 }], cash: null, top_ten: 0.7, equal: null,
  twice: { count: 1, weight: 0.48 }, pairs: { tickers: ["ALP", "FUNDX"], cells: [[1, 0.2], [0.2, 1]], left_out: 0 },
  sectors: [{ name: "Not known", known: false, weight: 0.52, companies: [] }], industries: [], countries: [], to_look_up: { count: 0, weight: 0 },
  theme: { name: "Example theme", weight: 0.5, companies: [{ key: "a", name: "Alpha", weight: 0.48, routes: [] }, { key: "b", name: "Beta", weight: 0.02, routes: [] }] },
  shared: [{ role: "supplier", key: "m", name: "Maker", held: 0.03, weight: 0.5, companies: [{ key: "a", name: "Alpha", weight: 0.48, link: "m-a" }] }],
  map, limits: ["Reports are old."],
};
const measures = { largest: null, top_ten: 0.7, sector: null, sector_unknown: 0.5, theme: 0.5, equal: 3 };
const tried: TryResult = {
  ready: true, missing: null, ticker: "BET", name: "Beta", amount: 500, new_money: true, weight: 0.1, is_fund: false, report: null,
  before: measures, after: { ...measures, equal: 2.5 }, verdict: { id: "more", label: "More of the same", text: "It adds to what you have." },
  already: { share: 1, new: 0, new_count: 0, rest: 0 }, new_sectors: [], shared: [], map, moves: [],
};

let sent: { url: string; body: unknown }[];
let answers: Record<string, unknown>;
beforeEach(() => {
  sent = [];
  answers = { "/api/explain": [], "/api/portfolios": [{ id: 1, name: "Example", kind: "hypothetical", tracks_cash: false, archived_at: null, entries: 1 }], "/api/portfolios/1/overlap": data };
  vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
  vi.stubGlobal("DOMMatrixReadOnly", class { m22 = 1; });
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") sent.push({ url, body: init.body ? JSON.parse(String(init.body)) : null });
    return Response.json(answers[url]);
  });
});
afterEach(cleanup);
const open = () => render(<MemoryRouter><SameBet portfolio={1} tracksCash={false} onOpened={async () => {}} /></MemoryRouter>);

test("a company held twice shows each way, and the fund's list is dated", async () => {
  open();
  const list = within(await screen.findByRole("list", { name: "Largest companies" }));
  expect(list.getByText("40.0% held directly, 8.0% through FUNDX")).toBeTruthy();
  expect(screen.getByText(/Holdings on Sep 30, 2026/)).toBeTruthy();
  expect(screen.getByText(/It is itself 3.0% of your portfolio/)).toBeTruthy();
  expect(screen.getByText(/cannot be said until everything is opened/)).toBeTruthy();
});

test("funds are opened only when asked, and a problem is said", async () => {
  answers["/api/portfolios/1/overlap/funds"] = { problems: ["FUNDY: several funds."], view: data };
  open();
  const button = await screen.findByRole("button", { name: "Look inside your funds" });
  expect(sent).toEqual([]);
  await userEvent.click(button);
  expect(await screen.findByText("FUNDY: several funds.")).toBeTruthy();
  expect(sent).toEqual([{ url: "/api/portfolios/1/overlap/funds", body: {} }]);
});

test("trying a company sends the typed amount and gives the verdict in words", async () => {
  answers["/api/portfolios/1/overlap/try"] = tried;
  open();
  await userEvent.type(await screen.findByLabelText("Ticker"), "bet");
  await userEvent.type(screen.getByLabelText("Amount in dollars"), "$1,500");
  await userEvent.click(screen.getByRole("button", { name: "Show the change" }));
  expect(await screen.findByText("More of the same")).toBeTruthy();
  expect(sent[0].body).toEqual({ ticker: "bet", amount: 1500, new_money: true });
});

test("the portfolio map draws every line at once and offers nothing to open", async () => {
  const { container } = render(<MemoryRouter><PortfolioMap onCenter={() => {}} /></MemoryRouter>);
  expect(await screen.findByText(/Not opened: FUNDY/)).toBeTruthy();
  await vi.waitFor(() => expect(container.querySelectorAll(".react-flow__edge").length).toBe(4));
  expect(screen.queryByRole("button", { name: "Close Alpha" })).toBeNull();
});

test("shared suppliers go left, held companies in the middle, customers right", () => {
  const spots = placeHeld(map, false);
  expect(spots.m.x).toBeLessThan(spots.a.x);
  expect(spots.c.x).toBeGreaterThan(spots.b.x);
});
