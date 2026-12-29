import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "./App";
import { percent, worth } from "./format";

const url = "https://www.sec.gov/Archives/x.htm";
const used = (id: string, value: number) => ({
  id, value, period: "Year ended Sep 26, 2026", end: "2026-09-26", yours: false, method: null, filed_on: "2026-11-03", url,
});
const cell = (share: number | null) => ({
  business: 900e9, equity: share === null ? null : 800e9, share, above_price: share === null ? null : share > 100, terminal_share: 0.5,
});
const row = (...shares: (number | null)[]) => shares.map(cell);
const company = {
  id: 1, name: "Apple Inc.", cik: 1, ticker: "AAPL", exchange: "Nasdaq", industry: "Computers", is_financial: false,
  facts_updated_at: null, currency: "USD", price: { day: "2026-12-23", close: 100, change: null, previous_day: null },
  market_cap: { value: null, missing: "x", notes: [] }, metrics: [], warnings: [],
};
const top = {
  type: "steady", suggested_type: "steady", type_reason: "It makes an operating profit.", currency: "USD", price: company.price,
  types: [{ id: "steady", label: "Steady and profitable" }, { id: "financial", label: "Bank" }], warnings: ["Interest is missing."],
};
const full = {
  ...top, problem: null, method: "dcf", unit: "share", rates: [0.08, 0.1, 0.12],
  basis: [used("revenue", 478.8e9)], bridge: [{ ...used("total_debt", 80e9), sign: -1 }], shares: used("shares_diluted", 14.7e9),
  scenarios: { bear: { growth: 0.02, margin: 0.2 }, base: { growth: 0.05, margin: 0.3 }, bull: { growth: 0.08, margin: 0.33 } },
  shared: { discount_rate: 0.1, terminal_growth: 0.025, tax_rate: 0.2, reinvestment: 0.01, start_margin: 0.3 },
  how: { growth: "From past growth.", margin: "From past margins.", discount_rate: "An assumption.", terminal_growth: "", tax_rate: "", reinvestment: "" },
  results: { bear: row(80, 60, -5), base: row(150, 110, 90), bull: row(200, 150, 120) },
  years: [{ year: 1, growth: 0.05, revenue: 500e9, operating_income: 1e9, tax: 1, reinvested: 1, cash_flow: 1, present_value: 1 }],
  sensitivities: [
    { title: "Sales growth", row: "growth", rows: [0, 0.02, 0.05, 0.07, 0.1], columns: [0.08, 0.09, 0.1, 0.11, 0.12], cells: Array(5).fill([1, 2, 110, null, 5]) },
  ],
  reverse: {
    missing: null, solved_for: "growth", value: 0.232, revenue_in_ten_years: 2e12, returns: { bear: 0.05, base: 0.06, bull: null },
    past: [{ label: "Last 5 years", value: 0.055 }], margins: [0.2, 0.3, 0.33], rates: [0.08, 0.1, 0.12], cells: Array(3).fill([0.1, 0.2, null]),
  },
  runway: null,
};
const multiples = {
  missing: null, price: company.price, period: "Year ended Sep 26, 2026", filed_on: "2026-11-03", url,
  rows: [
    { id: "price_to_earnings", value: 38.1, missing: null, usual: { low: 22.4, middle: 27.9, high: 35.3, years: 10 }, prices: { low: 58, middle: 73, high: 92 }, history: [{ end: "2025-09-27", day: "2025-11-03", close: 90, value: 36, missing: null }] },
    { id: "price_to_book", value: null, missing: "Equity is negative.", usual: null, prices: null, history: [{ end: "2025-09-27", day: "2025-11-03", close: 90, value: null, missing: "Gone" }] },
  ],
};
const summary = {
  type_label: "Steady and profitable", figures_to: "2026-09-26", price_on: "2026-12-23", status: "What the figures say", status_reason: "Figures alone cannot tell.",
  sections: [
    { id: "changed", title: "What changed", items: [{ kind: "calculated", text: "Revenue rose 11.7%.", about: "revenue", sources: [{ label: "10-K", filed_on: "2026-11-03", url }] }] },
    { id: "against", title: "Points to worry about", items: [] },
  ],
  gaps: ["No interest figure."], not_covered: ["Competitors."], questions: ["What would change your mind?"],
};
const dcf = {
  business: 1000e6, equity: 800e6, share: 8, terminal_share: 0.6, implied_growth: 0.21,
  years: [{ year: 1, revenue: 1, operating_income: 1, cash_flow: 1, present_value: 1 }], sensitivity: full.sensitivities[0],
};

const set = (id: number, name: string | null, changes: object) => ({
  id, name, changes, saved_at: "2026-12-20T18:00:00Z",
  result: { problem: null, unit: "share", currency: "USD", price: { day: "2026-12-19", close: 99 }, rates: [0.08, 0.1, 0.12], worth: { bear: [1, 2, 3], base: [4, 105, 6], bull: [7, 8, 9] } },
});
let valuation: unknown;
let refuse: string | null;
let sent: { path: string; body: Record<string, unknown> }[];
let kept: unknown[] | null;

beforeEach(() => {
  valuation = full;
  refuse = null;
  sent = [];
  kept = null;
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (path.startsWith("/api/companies/1/valuations") && kept) {
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        sent.push({ path, body });
        kept = [set(8, body.name, body.changes), ...kept];
      }
      if (init?.method === "DELETE") kept = kept.filter((k) => !path.endsWith(`/${(k as { id: number }).id}`));
      return Response.json(kept);
    }
    if (init?.method === "POST") {
      sent.push({ path, body: JSON.parse(String(init.body)) });
      if (refuse) return Response.json({ detail: refuse }, { status: 422 });
      return Response.json(path === "/api/tools/dcf" ? dcf : valuation);
    }
    const pages: Record<string, unknown> = {
      "/api/companies/1": company, "/api/companies/1/multiples": multiples, "/api/companies/1/summary": summary,
      "/api/companies/1/prices": { days: [], events: [], spin_offs: 0 },
      "/api/explain": [{ id: "revenue", title: "Revenue", what: "Sales.", why: "", watch_out: "", formula: null, related: [] }],
    };
    return path in pages ? Response.json(pages[path]) : Response.json({ detail: "Missing" }, { status: 404 });
  });
});
afterEach(cleanup);

const open = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

test("valuation shows a range, says above or below in words, and lists its sources", async () => {
  open("/companies/1?tab=valuation");
  const table = await screen.findByRole("region", { name: "Value by scenario and discount rate" });
  expect(within(table).getAllByRole("row")).toHaveLength(4);
  expect(table.textContent).toContain("$110.00above price");
  expect(table.textContent).toContain("Below zerobelow price");
  const main = screen.getByRole("main").textContent!;
  expect(main).toContain("23.2% a year for five years");
  expect(main).toContain("Last 5 years: 5.5%");
  expect(main).toContain("Interest is missing.");
  expect(main).toContain("filed Nov 3, 2026");
  expect(main).toContain("No single box is the answer");
  expect(await screen.findByText("38.1×")).toBeTruthy();
  expect(screen.getByRole("main").textContent).toContain("Price to book: Equity is negative.");
});

test("changing an assumption recalculates on the server and is marked as yours", async () => {
  open("/companies/1?tab=valuation");
  const field = await screen.findByLabelText("Base: Sales growth a year, years 1 to 5");
  await userEvent.clear(field);
  await userEvent.type(field, "12.5");
  await waitFor(() => expect(sent.at(-1)!.body).toEqual({ base: { growth: 0.125 } }));
  screen.getByText(/Yours\./);
  await userEvent.click(screen.getByRole("button", { name: "Undo my changes" }));
  await waitFor(() => expect(sent.at(-1)!.body).toEqual({}));
});

test("a figure the user found is sent in full units", async () => {
  open("/companies/1?tab=valuation");
  await userEvent.type(await screen.findByLabelText("Total debt"), "1,500");
  await waitFor(() => expect(sent.at(-1)!.body).toEqual({ total_debt: 1500e6 }));
});

test("an impossible number is not sent, and a refusal keeps the old results", async () => {
  open("/companies/1?tab=valuation");
  const rate = await screen.findByLabelText("Discount rate");
  await userEvent.clear(rate);
  await waitFor(() => expect(sent.length).toBeGreaterThan(0));
  await userEvent.type(rate, "2");
  screen.getByText(/Enter a number from 3 to 40/);
  expect(sent.every((s) => !("discount_rate" in s.body))).toBe(true);
  refuse = "Growth after year 10 must be lower than the discount rate.";
  await userEvent.type(rate, "0");
  expect((await screen.findByRole("alert")).textContent).toContain("must be lower than the discount rate");
  screen.getByRole("region", { name: "Value by scenario and discount rate" });
});

test("switching the type asks the server again", async () => {
  open("/companies/1?tab=valuation");
  await userEvent.selectOptions(await screen.findByLabelText("Type of company"), "financial");
  await waitFor(() => expect(sent.at(-1)!.body).toEqual({ type: "financial" }));
});

test("no estimate gives the reason instead of a number", async () => {
  valuation = { ...top, problem: "Valuing this company needs revenue." };
  open("/companies/1?tab=valuation");
  await screen.findByText("Valuing this company needs revenue.");
  expect(screen.queryByText("What it may be worth")).toBeNull();
});

test("the summary names its sources, its gaps and its limits", async () => {
  open("/companies/1?tab=summary");
  await screen.findByRole("heading", { name: "What the figures say" });
  const main = screen.getByRole("main").textContent!;
  expect(main).toContain("not by AI");
  expect(main).toContain("Calculated10-K, Nov 3, 2026");
  expect(main).toContain("That does not mean there are none.");
  expect(main).toContain("No interest figure.");
  expect(screen.getByRole("link", { name: "10-K" }).getAttribute("href")).toBe(url);
});

test("the calculator is labelled as an example until a number changes", async () => {
  open("/tools");
  await screen.findByText("$8.00");
  screen.getByText("Example, not a real company");
  expect(screen.getByRole("main").textContent).toContain("sales to grow about 21.0% a year");
  const field = screen.getByLabelText("Discount rate");
  await userEvent.clear(field);
  expect(screen.getByRole("alert").textContent).toContain("Fill in every box.");
  await userEvent.type(field, "9");
  await waitFor(() => expect(sent.at(-1)!.body.discount_rate).toBe(0.09));
  expect(screen.queryByText("Example, not a real company")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();
});

test("worth never shows a negative share price", () => {
  expect(worth(-3, "share", "USD")).toBe("Below zero");
  expect(worth(12.345, "share", "USD")).toBe("$12.35");
  expect(worth(2e9, "equity", "TWD")).toBe("TWD 2 billion");
  expect(percent(0.0551)).toBe("5.5%");
});

test("saved assumptions load by themselves, and can be saved again and deleted", async () => {
  kept = [set(7, "Careful", { tax_rate: 0.3 })];
  open("/companies/1?tab=valuation");
  await screen.findByText(/Using the assumptions you saved on Dec 20, 2026/);
  expect(sent[0]).toEqual({ path: "/api/companies/1/valuation", body: { tax_rate: 0.3 } });
  expect(screen.getByRole("main").textContent).toContain("Base case then: $105.00 a share. Price then: $99.00 on Dec 19, 2026.");
  const field = await screen.findByLabelText("Base: Sales growth a year, years 1 to 5");
  await userEvent.clear(field);
  await userEvent.type(field, "12.5");
  await waitFor(() => expect(screen.getByRole("main").textContent).toContain("then save them to keep them"));
  await userEvent.type(screen.getByLabelText("Name, if you like"), "Hopeful");
  await userEvent.click(screen.getByRole("button", { name: "Save my assumptions" }));
  await screen.findByText(/Hopeful, Dec 20, 2026 \(in use\)/);
  expect(sent.find((s) => s.path.endsWith("valuations"))!.body).toMatchObject({ name: "Hopeful", changes: { tax_rate: 0.3, base: { growth: 0.125 } } });
  await userEvent.click(screen.getByRole("button", { name: /Delete Careful/ }));
  await waitFor(() => expect(screen.queryByText(/Careful/)).toBeNull());
});
