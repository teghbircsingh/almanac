import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import type { PortfolioView } from "./api";
import { App } from "./App";
import { path } from "./portfolio/ValueChart";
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
  pages = { "/api/explain": [], "/api/portfolios": [saved], "/api/portfolios/1": view };
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    if (method !== "GET") {
      sent.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : null });
      if (refuse) return Response.json({ detail: refuse }, { status: 409 });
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
