import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "./App";
import type { DriverNode, FlowStep } from "./api";
import { dateTicks } from "./components/chart";
import { lookOf } from "./components/Waterfall";

const url = "https://www.sec.gov/Archives/x.htm";
const figure = { value: 200e6, filed_on: "2026-02-25", form: "10-K", url, tag: "Revenues", basis: "reported" as const, method: null, original_value: null, earlier: [], notes: [] };
const step = (id: string, label: string, kind: "total" | "change", amount: number, after: number, found = true): FlowStep => ({
  id, label, kind, amount, after, line: found ? id : null, figure: found ? { ...figure, value: amount } : null,
  method: found ? null : "What is left between the lines above", per_100: amount / 2e6, after_per_100: after / 2e6,
});
const part = (steps: FlowStep[], takeaway: string) => ({ steps, problem: null, takeaway });
const node = (id: string, label: string, was: number, now: number, more: Partial<DriverNode> = {}): DriverNode => ({
  id, label, sign: null, was, now, unit: "money", help: id, input: null, filed_on: "2026-02-25", url, basis: "reported", children: [], ideas: [], customers: [], ...more,
});
const link = (key: string, from: string, to: string, more = {}) => ({
  key, from, to, type: "supplies", two_way: false, direct: true, confidence: "confirmed", active: true,
  summary: `${from} sells to ${to}.`, provides: null, depends: null, importance: null, limits: "Limits text",
  first_seen: "2026-01-01", last_checked: "2026-12-26", added_by: "almanac", amount: null,
  evidence: [{ publisher: "X", document: "X 10-K", url, filed_on: "2026-02-01", period_end: "2025-12-31", summary: "S", find_text: "F", amount: null, unit: null, amount_of: null, is_share: 0 }], ...more,
});
const kinds = [
  { id: "supplies", label: "Supply", out: "Customer", into: "Supplier", direct: true, two_way: false, why: "", effect: "", weaken: "", strengthen: "", monitor: "" },
  { id: "competes", label: "Competition", out: "Competitor", into: "Competitor", direct: false, two_way: true, why: "", effect: "", weaken: "", strengthen: "", monitor: "" },
];
const nodes = [["one", "One"], ["two", "Two"], ["mid", "Middle"], ["far", "Far"]].map(([key, name]) => ({ key, name }));
const windowOf = (id: string, label: string, value: number | null) => ({
  id, label, days: 30, value, range: value === null ? null : [0.2, 0.7], missing: value === null ? "Needs 1,260 shared trading days. There are 300." : null,
  from: "2026-11-01", to: "2026-12-23", market: null, market_range: null, market_missing: "Prices of the market fund have not been downloaded yet.",
  words: "0.51 means a moderate tendency to move together.", biggest: { day: "2026-11-23", a: 0.315, b: 0.068, without: 0.57 },
});
const side = (value: number | null) => ({ value, missing: value === null ? "No figure." : null, unit: "percent", currency: "USD", filed_on: "2026-02-25", url });

let pages: Record<string, unknown>;
let posts: { url: string; body: unknown }[];

beforeEach(() => {
  posts = [];
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  pages = {
    "/api/explain": [{ id: "remainder", title: "Everything else", what: "What is left over.", why: "Why", watch_out: "Care", formula: null, related: [] }],
    "/api/companies/1": {
      id: 1, name: "One Corp", cik: 1, ticker: "ONE", exchange: "Nasdaq", industry: "Chips", is_financial: false, facts_updated_at: null, currency: "USD",
      price: null, market_cap: { value: null, missing: "No price.", notes: [] }, metrics: [], warnings: [], map_key: "one",
    },
    "/api/companies/1/prices": { source: "Alpaca", currency: "USD", freshness: "", events: [], spin_offs: 0, days: [] },
    "/api/companies/1/money-flow": {
      currency: "USD", is_financial: false, warnings: [], trend: "Trend sentence.",
      years: [
        { label: "Year ended Jan 25, 2026", end: "2026-01-25",
          sales: part([step("revenue", "Revenue", "total", 200e6, 200e6), step("cost_of_revenue", "Cost of revenue", "change", -80e6, 120e6), step("minority", "Other items", "change", 1e6, 121e6, false), step("net_income", "Net income", "total", 121e6, 121e6)], "Sales takeaway."),
          cash: part([step("net_income", "Net income", "total", 121e6, 121e6), step("depreciation", "Add back depreciation", "change", 10e6, 131e6), step("operating_cash_flow", "Cash from operations", "total", 131e6, 131e6)], "Cash takeaway.") },
        { label: "Year ended Jan 26, 2025", end: "2025-01-26", sales: { steps: [], problem: "No sales.", takeaway: null }, cash: { steps: [], problem: "This picture would mislead.", takeaway: null } },
      ],
      rows: [], row_years: [],
    },
    "/api/compare/choices": [
      { ref: "1", name: "One", ticker: "ONE", company_id: 1, map_key: "one" },
      { ref: "2", name: "Two", ticker: "TWO", company_id: 2, map_key: "two" },
      { ref: "mid", name: "Middle", ticker: null, company_id: null, map_key: "mid" },
    ],
    "/api/compare?a=1&b=2": {
      a: { ref: "1", name: "One", ticker: "ONE", company_id: 1, map_key: "one", year: "Year ended A" },
      b: { ref: "2", name: "Two", ticker: "TWO", company_id: 2, map_key: "two", year: "Year ended B" },
      takeaway: "They are linked only through others, such as Middle.",
      relations: { nodes, kinds, links: [link("x1", "mid", "one"), link("x2", "mid", "two", { type: "competes", two_way: true, direct: false })], direct: [], paths: [{ stops: ["one", "mid", "two"], links: ["x1", "x2"], indirect: true, ended: false }], more_paths: 2, shared: {}, missing: null },
      explanations: [
        { id: "industry", title: "Same industry", state: "found", text: "Both make chips." },
        { id: "customers", title: "Customers in common", state: "not_found", text: "None." },
        { id: "rates", title: "Interest rates", state: "unknown", text: "Not checked." },
      ],
      figures: { missing: null, differences: ["A big gap."], notes: ["Their years end 100 days apart."], rows: [{ id: "net_margin", a: side(0.5), b: side(null) }] },
      movement: {
        missing: null, limits: ["It never shows why."], source: "Alpaca", freshness: "End of day", from: "2021-01-01", to: "2026-12-23", count: 300, left_out: 1,
        windows: [windowOf("30d", "30 days", 0.6), windowOf("1y", "1 year", 0.51), windowOf("5y", "5 years", null)],
        rolling: [{ day: "2026-12-16", value: 0.4 }, { day: "2026-12-23", value: 0.5 }], rolling_days: 90, stability: "Fairly steady.", unstable: false,
        points: [["2026-12-22", 0.01, -0.02], ["2026-12-23", 0.044, 0.025]],
        market_fund: { ticker: "SPY", name: "SPDR S&P 500 ETF Trust", to: null }, market_words: null,
      },
    },
    "/api/connections": { entities: [], total: 4, checked_on: "2026-12-26" },
    "/api/connections/shapes?center=one": {
      center: "one", nodes, kinds,
      links: [link("x1", "mid", "one", { amount: { amount: 49, unit: "percent", amount_of: "One's purchases", is_share: 1 } }), link("x3", "far", "mid"), link("x4", "one", "two")],
      chain: { "-2": [{ key: "far", link: "x3", via: "mid" }], "-1": [{ key: "mid", link: "x1", via: null }], "1": [], "2": [] },
      ecosystem: [{ name: "Chips", members: [{ key: "one", links: [] }, { key: "mid", links: ["x1"] }, { key: "far", links: [] }] }],
      depends: [{ key: "mid", link: "x1", side: "supplier", share: 49 }, { key: "two", link: "x4", side: "customer", share: null }],
    },
  };
  const profit = {
    problem: null, label: "Year ended Jan 25, 2026", end: "2026-01-25", yours: [], takeaway: "Change a number to see.",
    inputs: [{ id: "sales_change", label: "Change in sales", help: "revenue_growth", start: 0, low: -0.5, high: 1 }, { id: "sga", label: "Overhead, share of sales", help: "sga", start: 0.15, low: -1, high: 5 }],
    effects: [{ id: "sga", label: "Any cost lower by 1 point of sales", effect: 1.6e6, share: 0.03 }],
    tree: node("net_income", "Net income", 49e6, 49e6, { children: [node("revenue", "Revenue", 200e6, 200e6, {
      ideas: [{ id: "price", label: "Average price", text: "Raising it lifts sales." }],
      customers: [{ name: "Big Buyer", share: 22, of: "One's revenue", document: "One 10-K", filed_on: "2026-02-25", url }],
    })] }),
  };
  vi.stubGlobal("fetch", async (address: string, options?: RequestInit) => {
    if (options?.method === "POST") {
      const body = options.body ? JSON.parse(String(options.body)) : undefined;
      posts.push({ url: address, body });
      if (address.endsWith("/drivers")) {
        const changed = body.replay.sales_change;
        return Response.json({
          currency: "USD", value: { problem: "No base figures." },
          profit: changed ? { ...profit, takeaway: "Net income would have been 14% higher.", tree: { ...profit.tree, now: 56e6 } } : profit,
        });
      }
      return Response.json({ detail: "Add your free Alpaca keys in Settings first." }, { status: 400 });
    }
    return address in pages ? Response.json(pages[address]) : Response.json({ detail: `No page ${address}` }, { status: 404 });
  });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
const open = (at: string) => render(<MemoryRouter initialEntries={[at]}><App /></MemoryRouter>);

test("a waterfall says in words what each kind of bar means", () => {
  expect(lookOf({ kind: "total", amount: -5 })).toBe("total");
  expect(lookOf({ kind: "change", amount: -5 })).toBe("minus");
  expect(lookOf({ kind: "change", amount: 5 })).toBe("plus");
});
test("date labels mark new months, or new years on long charts", () => {
  const days = ["2025-11-28", "2025-12-01", "2025-12-31", "2026-01-02", "2026-02-02"];
  expect(dateTicks(days, 8, false).map((t) => t[1])).toEqual(["Dec", "Jan 2026", "Feb"]);
  expect(dateTicks(days, 8, true)).toEqual([[3, "2026"]]);
});

test("each step of $100 shows its amount, sum and filing", async () => {
  open("/companies/1?tab=money");
  const steps = await screen.findByRole("list", { name: /From sales to profit/ });
  expect(within(steps).getByRole("button", { name: /Cost of revenue.*−\$40\.00/ })).toBeTruthy();
  await userEvent.click(within(steps).getByRole("button", { name: /Cost of revenue/ }));
  const box = screen.getByRole("dialog", { name: "Cost of revenue" });
  expect(box.textContent).toContain("−$80 million ÷ $200 million of sales × 100 = −$40.00");
  expect(within(box).getByRole("link", { name: /10-K on sec\.gov/ }).getAttribute("href")).toBe(url);
});
test("a step without a filing says how it was calculated", async () => {
  open("/companies/1?tab=money");
  await userEvent.click(await screen.findByRole("button", { name: /Other items/ }));
  const box = screen.getByRole("dialog", { name: "Other items" });
  expect(box.textContent).toContain("Calculated by Almanac. What is left between the lines above.");
  expect(box.textContent).toContain("What is left over.");
});
test("another year can have no picture, and says why", async () => {
  open("/companies/1?tab=money");
  await userEvent.selectOptions(await screen.findByLabelText("Year"), "2025-01-26");
  expect(screen.getByText("Unavailable. No sales.")).toBeTruthy();
  expect(screen.getByText(/would mislead/)).toBeTruthy();
});

test("changing a driver sends only that number and shows was and now", async () => {
  open("/companies/1?tab=drivers");
  const input = await screen.findByLabelText("Change in sales");
  await userEvent.clear(input);
  await userEvent.type(input, "10");
  expect(await screen.findByText(/14% higher/)).toBeTruthy();
  expect(posts.at(-1)!.body).toEqual({ replay: { sales_change: 0.1 }, value: {} });
  expect(screen.getByText(/was \$49 million, now/)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Back to the real year" }));
  expect(await screen.findByText("Change a number to see.")).toBeTruthy();
  expect((screen.getByLabelText("Change in sales") as HTMLInputElement).value).toBe("0");
});
test("an impossible number is refused in words and never sent", async () => {
  open("/companies/1?tab=drivers");
  const input = await screen.findByLabelText("Change in sales");
  await userEvent.clear(input);
  await userEvent.type(input, "900");
  expect(screen.getByText(/Enter a number from -50 to 100/)).toBeTruthy();
  expect(posts.every((p) => (p.body as { replay: { sales_change?: number } }).replay.sales_change !== 9)).toBe(true);
});
test("branches open to disclosed customers and ideas without numbers", async () => {
  open("/companies/1?tab=drivers");
  await screen.findByRole("button", { name: "What net income is made of" });
  await userEvent.click(screen.getByRole("button", { name: "What revenue is made of" }));
  // Two levels are open at first, so the click closed it. Open it again.
  await userEvent.click(screen.getByRole("button", { name: "What revenue is made of" }));
  expect(screen.getByText(/Big Buyer/).textContent).toContain("22% of One's revenue");
  expect(screen.getByText(/has no figures for these/)).toBeTruthy();
  expect(screen.getByText("Unavailable. No base figures.")).toBeTruthy();
});

test("comparing shows paths with evidence, and words for every state", async () => {
  open("/compare?a=one&b=2");
  expect(await screen.findByText(/linked only through others/)).toBeTruthy();
  expect(screen.getByText("Includes an indirect link")).toBeTruthy();
  expect(screen.getByText("2 more not shown.")).toBeTruthy();
  for (const word of ["Found", "Not found", "Unknown"]) expect(screen.getByText(word)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: /Supply, Middle to One/ }));
  expect(screen.getByRole("dialog").textContent).toContain("mid sells to one.");
});
test("correlation comes with its range, its oddest day and its gaps", async () => {
  open("/compare?a=1&b=2");
  expect(await screen.findByText(/likely range is 0\.20 to 0\.70/)).toBeTruthy();
  expect(screen.getByText(/Without that one day the correlation is 0\.57/)).toBeTruthy();
  expect(screen.getByText(/Needs 1,260 shared trading days/)).toBeTruthy();
  expect(screen.getByText(/1 spin-off day is left out/)).toBeTruthy();
  const dots = screen.getByRole("slider", { name: /Daily moves/ });
  dots.focus();
  await userEvent.keyboard("{Home}");
  expect(dots.getAttribute("aria-valuetext")).toBe("Dec 22, 2026: One +1.0%, Two −2.0%");
});
test("the market fund is downloaded only on request, and a failure is explained", async () => {
  open("/compare?a=1&b=2");
  const button = await screen.findByRole("button", { name: "Download the market fund" });
  expect(posts).toEqual([]);
  await userEvent.click(button);
  expect(await screen.findByText(/Add your free Alpaca keys/)).toBeTruthy();
  expect(posts.map((p) => p.url)).toEqual(["/api/market-fund"]);
});
test("compare starts by asking for two companies", async () => {
  open("/compare");
  expect(await screen.findByText("Choose two companies to start.")).toBeTruthy();
  await userEvent.selectOptions(screen.getByLabelText("First company"), "1");
  await userEvent.selectOptions(screen.getByLabelText("Second company"), "2");
  expect(await screen.findByRole("heading", { name: "One and Two" })).toBeTruthy();
});

test("the map can be read as a supply chain, an ecosystem or a dependency list", async () => {
  open("/connections?center=one&view=chain");
  expect(await screen.findByRole("button", { name: /Far.*Middle: supplier/ })).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Dependency" }));
  expect(await screen.findByRole("button", { name: /Middle \(supplier\).*49% of One's purchases/ })).toBeTruthy();
  expect(screen.getByText("Not disclosed does not mean small.")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Ecosystem" }));
  await userEvent.click(await screen.findByRole("button", { name: /Middle/ }));
  expect(screen.getByRole("dialog", { name: "Supply: Middle to One" })).toBeTruthy();
});
