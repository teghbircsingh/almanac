import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import type { PortfolioView, Ratings, RiskReady, StressData } from "./api";
import { App } from "./App";
import { path } from "./components/chart";
import { gain, money } from "./portfolio/words";

// Made-up holdings only.
const saved = { id: 1, name: "Example", kind: "hypothetical" as const, tracks_cash: true, archived_at: null, entries: 2 };
const view: PortfolioView = {
  portfolio: saved,
  problem: null,
  totals: { value: 1659, known_value: 1659, missing: [], cash: 999, money_in: 1500, money_out: 0, put_in: 1500, cost: 501, unrealized: 159, realized: 0, dividends: 0, interest: 0, fees: 0, trade_fees: 1, gain: 159 },
  holdings: [{ security_id: 5, ticker: "EXA", name: "Example A", company_id: 3, shares: 10, cost: 501, average_cost: 50.1, price: { value: 66, day: "2025-03-06", change: 0.1, source: "Alpaca, end of day" }, value: 660, gain: 159, gain_percent: 0.317, weight: 0.4, old_price: true, dividends: 0, realized: 0, own_price_days: [], lots: [{ day: "2025-03-03", shares: 10, cost: 501 }] }],
  sold: [],
  performance: {
    days: [
      { day: "2025-03-03", value: 999, put_in: 1000, growth: 0.999 },
      { day: "2025-03-06", value: 1659, put_in: 1500, growth: 1.14 },
    ],
    to: "2025-03-06",
    time: { total: 0.14, yearly: null, from: "2025-03-03", partial: null },
    time_missing: null,
    money: null,
    money_missing: "No single answer fits.",
    latest_day: { day: "2025-03-06", change: 60, percent: 0.0375 },
    waiting: 0,
  },
  notes: [{ tone: "warn", text: "EXA paid 1 dividend you have not entered." }],
  expected_day: "2026-12-24",
  imports: [{ id: 4, file_name: "old.csv", imported_at: "2026-12-27T10:00:00Z", entries: 1 }],
  entries: [
    { id: 11, kind: "buy", day: "2025-03-03", ticker: "EXA", quantity: "10", price: "50", amount: "-501", fees: "1", note: null, import_id: null },
    { id: 10, kind: "deposit", day: "2025-03-03", ticker: null, quantity: null, price: null, amount: "1000", fees: "0", note: null, import_id: 4 },
  ],
};
const figure = (value: number, market: number | null = null, range: [number, number] | null = null) => ({ value, market, range, missing: null });
const none = (missing: string) => ({ value: null, market: null, range: null, missing });
const group = (name: string, known = true) => ({ name, known, value: 660, weight: 0.4, holdings: [{ ticker: "EXA", weight: 0.4, industry: "Made up" }] });
const risk: RiskReady = {
  ready: true,
  figures: {
    from: "2025-03-03", to: "2025-03-06", count: 2, market_missing: null, cash_rate: null,
    falls: [{ day: "2025-03-03", value: 0 }, { day: "2025-03-06", value: -0.2 }],
    fall: { ...figure(-0.2, -0.1), now: -0.2, from: "2025-03-03", to: "2025-03-06", recovered: null },
    volatility: figure(0.24, 0.15), beta: figure(1.3, 1, [1.1, 1.5]),
    sharpe: none("Needs the yearly interest rate on safe cash."), sortino: none("Needs a year of daily returns."),
  },
  exposure: {
    sectors: [group("Technology")], places: [group("Reports to the SEC as a US company")], currencies: [group("USD")],
    cash: { value: 999, weight: 0.6 }, largest: [{ ticker: "EXA", weight: 0.4 }], top_five: 0.4, equal_holdings: 1,
    correlation: { tickers: ["EXA", "EXB"], cells: [[1, -0.25], [-0.25, 1]], average: -0.25, missing: null, closest: { a: "EXA", b: "EXB", value: -0.25 }, left_out: 0, days: 252 },
  },
  health: [
    { id: "company", title: "Does one company decide a lot?", tone: "watch", text: "EXA is 40% of the total.", rule: "Watch over 20%." },
    { id: "cash", title: "How much is in cash?", tone: "good", text: "60% is cash.", rule: "Watch above 25%." },
  ],
  not_covered: ["Upcoming events."], missing: [],
  comparison: {
    fund: { ticker: "SPY", name: "Example fund", to: "2025-03-06", behind: true }, missing: null, from: "2025-03-03", to: "2025-03-06", yours: 1659, market: 1700,
    growth: { from: "2025-03-03", yours: 0.14, market: 0.05 },
    days: [{ day: "2025-03-03", value: 999, fund: 1000, put_in: 1000 }, { day: "2025-03-06", value: 1659, fund: 1700, put_in: 1500 }],
  },
  betas: [],
};
const ratings: Ratings = {
  holdings: [{ security_id: 5, ticker: "EXA", company_id: 3, weight: 0.4, long: "Avoid for now", lean: "sell", short: "Mixed", price_on: "2025-03-06" }],
  check: { id: "ratings", title: "Does Almanac's outlook lean against anything?", tone: "watch", text: "It leans sell on EXA.", rule: "Not proven." },
};
const stress: StressData = {
  missing: null, value: 1659, sectors: ["Technology"], sector: "Technology", holdings: [{ security_id: 5, ticker: "EXA" }], security_id: 5,
  scenarios: [{ id: "market", title: "The whole market falls 20%", assumes: "By beta.", amount: -171.6, percent: -0.103, missing: null, market: null, from: null, to: null, guessed: ["EXA"], rows: [{ ticker: "EXA", change: -0.26, amount: -171.6, how: "Beta 1.30" }] }],
};
const row = { line: 2, status: "new", reason: null, kind: "buy", day: "2025-03-03", ticker: "EXA", quantity: "5", price: "10", amount: "-50", fees: "0", text: "Buy" };
const preview = {
  header: ["Date", "Action"], columns: { date: "Date", kind: "Action" }, problem: null, counts: { new: 1, duplicate: 0, skipped: 1 }, new_tickers: ["EXA"],
  rows: [row, { ...row, line: 3, status: "skipped", reason: "The date is in the future.", kind: null }],
};

let pages: Record<string, unknown>;
let sent: { url: string; method: string; body: unknown }[];
let refuse: string | null;

beforeEach(() => {
  sent = [];
  refuse = null;
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  pages = { "/api/explain": [], "/api/portfolios": [saved], "/api/portfolios/1": view, "/api/portfolios/1/risk": risk, "/api/portfolios/1/ratings": ratings };
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    if (method !== "GET") {
      sent.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : null });
      if (refuse) return Response.json({ detail: refuse }, { status: 409 });
      if (url.endsWith("/stress")) return Response.json(stress);
      if (url.endsWith("/preview")) return Response.json(preview);
      if (url.endsWith("/prices")) return Response.json({ loaded: 0, problems: ["FUNDX: no prices."], view });
      if (url === "/api/portfolios") return Response.json(saved, { status: 201 });
      return Response.json(view);
    }
    return Response.json(pages[url]);
  });
});
afterEach(cleanup);

const open = () =>
  render(
    <MemoryRouter initialEntries={["/portfolio"]}>
      <App />
    </MemoryRouter>,
  );

test("the first portfolio is created with its kind and cash choice", async () => {
  pages["/api/portfolios"] = [];
  open();
  await userEvent.type(await screen.findByLabelText("Name"), "Mine");
  await userEvent.click(screen.getByLabelText(/Hypothetical/));
  await userEvent.click(screen.getByLabelText(/Follow cash/));
  await userEvent.click(screen.getByRole("button", { name: "Create portfolio" }));
  expect(sent[0].body).toEqual({ name: "Mine", kind: "hypothetical", tracks_cash: false });
});

test("the overview keeps gains apart from deposits and dates every price", async () => {
  open();
  expect((await screen.findByText("Total value")).parentElement!.textContent).toContain("$1,659.00");
  expect(screen.getAllByText("Hypothetical").length).toBeGreaterThan(0);
  const holdings = screen.getByRole("region", { name: "Holdings" });
  expect(holdings.textContent).toContain("Mar 6, 2025");
  expect(holdings.textContent).toContain("Old price");
  await screen.findByText(/No single answer fits/);
  await screen.findByText(/less than a year/);
  await screen.findByText(/EXA paid 1 dividend/);
  const chart = screen.getByRole("slider");
  expect(chart.getAttribute("aria-valuetext")).toBe("Mar 6, 2025: value $1,659.00, $1,500.00 put in");
  chart.focus();
  await userEvent.keyboard("{Home}");
  expect(chart.getAttribute("aria-valuetext")).toContain("Mar 3, 2025: value $999.00");
  await userEvent.click(screen.getByRole("button", { name: "Growth of $100" }));
  expect(screen.getByRole("slider").getAttribute("aria-valuetext")).toContain("$100 became $114.00");
});

test("a missing price is said, and prices are fetched only when asked", async () => {
  pages["/api/portfolios/1"] = { ...view, totals: { ...view.totals!, value: null, missing: ["FUNDX"], gain: null, unrealized: null } };
  open();
  await screen.findByText(/No price for FUNDX/);
  expect(sent).toEqual([]);
  await screen.findByText(/never your\s+shares or amounts/);
  await userEvent.click(screen.getByRole("button", { name: "Get latest prices" }));
  await screen.findByText("FUNDX: no prices.");
});

test("an entry sends what was typed, and a refusal keeps the form open", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Add an entry" }));
  const dialog = within(screen.getByRole("dialog"));
  await userEvent.type(dialog.getByLabelText("Ticker"), "exa");
  await userEvent.type(dialog.getByLabelText("Shares"), "1,000.5");
  await userEvent.type(dialog.getByLabelText("Price per share"), "$20");
  refuse = "This sells too many.";
  await userEvent.click(dialog.getByRole("button", { name: "Save entry" }));
  await dialog.findByText("This sells too many.");
  expect(sent[0].body).toMatchObject({ kind: "buy", ticker: "exa", quantity: "1000.5", price: "20", amount: null, fees: "0" });
  await userEvent.selectOptions(dialog.getByLabelText("Type"), "deposit");
  expect(dialog.queryByLabelText("Ticker")).toBeNull();
  dialog.getByLabelText("Amount");
});

test("deleting asks first", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Entries" }));
  await userEvent.click(screen.getByRole("button", { name: "Delete Buy EXA, Mar 3, 2025" }));
  expect(sent).toEqual([]);
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Delete" }));
  expect(sent[0]).toMatchObject({ url: "/api/portfolios/1/entries/11", method: "DELETE" });
});

test("a file is checked before it is saved", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Import a file" }));
  await userEvent.upload(screen.getByLabelText("CSV file"), new File(["Date,Action\n"], "mine.csv", { type: "text/csv" }));
  await screen.findByText("The date is in the future.");
  expect(sent.map((s) => s.url)).toEqual(["/api/portfolios/1/imports/preview"]);
  await userEvent.click(screen.getByRole("button", { name: "Save 1 entry" }));
  expect(sent[1]).toMatchObject({ url: "/api/portfolios/1/imports", body: { file_name: "mine.csv", text: "Date,Action\n" } });
});

test("entries that contradict each other show the reason instead of figures", async () => {
  pages["/api/portfolios/1"] = { ...view, problem: "This sells 11 shares.", totals: null, performance: null, holdings: [] };
  open();
  await screen.findByText("This sells 11 shares.");
});

test("numbers and gaps", () => {
  expect([money(-1234.5), money(-0.001), gain(5), gain(0)]).toEqual(["−$1,234.50", "$0.00", "+$5.00", "$0.00"]);
  expect(path([1, null, 2, 3], (i) => i, (v) => v)).toBe("M0.0,1.0M2.0,2.0L3.0,3.0");
});

test("health puts what needs attention first and the outlook sits beside each holding", async () => {
  open();
  const health = (await screen.findByRole("heading", { name: "Portfolio health" })).closest("section")!;
  await within(health).findByText("It leans sell on EXA.");
  expect(health.textContent).toContain("2 to watch");
  expect(within(health).getByText("60% is cash.").closest("details")!.open).toBe(false);
  await within(screen.getByRole("region", { name: "Holdings" })).findByText("Leans sell");
});

test("risk compares with the fund, gives reasons for gaps and saves a cash rate", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Risk and market" }));
  await screen.findByText(/You have \$41\.00 less than if the same money had gone into SPY/);
  const chart = screen.getByRole("slider", { name: /market fund/ });
  expect(chart.getAttribute("aria-valuetext")).toBe("Mar 6, 2025: yours $1,659.00, SPY $1,700.00, $1,500.00 put in");
  await screen.findByText(/Not made good yet/);
  await screen.findByText("Needs a year of daily returns.");
  expect(screen.getByRole("region", { name: "Correlation between holdings" }).textContent).toContain("−0.25");
  await userEvent.type(screen.getByLabelText(/Interest on safe cash/), "4.2%");
  await userEvent.click(screen.getByRole("button", { name: "Save rate" }));
  expect(sent.find((s) => s.method === "PUT")).toMatchObject({ url: "/api/settings", body: { cash_rate: "4.2" } });
  expect(sent.some((s) => s.url === "/api/market-fund")).toBe(false);
});

test("a stress test sends the chosen fall and says what is a guess", async () => {
  open();
  await userEvent.click(await screen.findByRole("button", { name: "Risk and market" }));
  await screen.findByText(/Rough guess for EXA/);
  const fall = screen.getByLabelText("The market falls");
  await userEvent.clear(fall);
  await userEvent.type(fall, "35");
  await vi.waitFor(() => expect(sent.filter((s) => s.url.endsWith("/stress")).at(-1)!.body).toMatchObject({ market: 0.35 }));
});

test("home shows real money before a hypothetical portfolio", async () => {
  pages["/api/portfolios"] = [saved, { ...saved, id: 2, name: "Mine", kind: "actual" }];
  pages["/api/portfolios/2"] = view;
  pages["/api/portfolios/2/risk"] = risk;
  render(<MemoryRouter initialEntries={["/"]}><App /></MemoryRouter>);
  await screen.findByText("EXA is 40% of the total.");
  await screen.findByText("Real money");
  expect(screen.getByRole("link", { name: "Open portfolio" }).getAttribute("href")).toBe("/portfolio/2");
});
