import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "./App";
import type { PriceDay } from "./api";
import { ticks } from "./components/chart";
import { ranges, rangeStart, within as slice } from "./components/PriceChart";
import { bigMoney, metricValue, statementNumber } from "./format";

const url = "https://www.sec.gov/Archives/x.htm";
const base = { filed_on: "2026-11-03", form: "10-K", url, tag: "Tag", basis: "reported", method: null, original_value: null, earlier: [], notes: [] };
const history = (value: number | null, missing: string | null = null) => [
  { label: "Year ended Sep 26, 2026", end: "2026-09-26", value, missing },
];
let pages: Record<string, unknown>;
let failing: string | null;
const posts: string[] = [];

beforeEach(() => {
  failing = null;
  posts.length = 0;
  // jsdom has no layout, so give its dialog the two methods the app uses.
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  pages = {
    "/api/companies": [],
    "/api/search?q=": { listed: 5, has_email: true, results: [] },
    "/api/search?q=apple": { listed: 5, has_email: true, results: [
      { ticker: "AAPL", name: "Apple Inc.", exchange: "Nasdaq", cik: 1, company_id: null },
      { ticker: "APLE", name: "Apple Hospitality", exchange: "NYSE", cik: 2, company_id: 7 },
    ] },
    "/api/explain": [
      { id: "revenue", title: "Revenue", what: "What customers were charged.", why: "Why text", watch_out: "Care text", formula: null, related: [] },
      { id: "net_margin", title: "Net margin", what: "Cents of profit.", why: "Why", watch_out: "Care", formula: "Net income ÷ revenue", related: ["revenue"] },
    ],
    "/api/companies/1": {
      id: 1, name: "Apple Inc.", cik: 1, ticker: "AAPL", exchange: "Nasdaq", industry: "Computers",
      is_financial: false, facts_updated_at: null, currency: "USD",
      price: { day: "2026-12-23", close: 342.43, change: -0.0123, previous_day: "2026-12-22" },
      market_cap: { value: null, missing: "No share count.", notes: [] },
      metrics: [
        { id: "net_margin", unit: "percent", lines: [], filed_on: "2026-11-03", url, history: history(0.276) },
        { id: "interest_coverage", unit: "times", lines: [], filed_on: null, url: null, history: history(null, "No interest figure.") },
      ],
      warnings: ["A newer report is missing."], map_key: null,
    },
    "/api/companies/1/warnings": [],
    "/api/companies/1/prices": {
      source: "Alpaca", currency: "USD", freshness: "End of day", events: [], spin_offs: 1,
      days: [["2026-12-21", 400, 100, 99], ["2026-12-22", 110, 110, 110], ["2026-12-23", 105, 105, 105]],
    },
    "/api/companies/1/statements?period=annual": {
      currency: "USD", kind: "annual", warnings: [],
      lines: [
        { id: "revenue", label: "Revenue", statement: "income", unit: "money" },
        { id: "eps_diluted", label: "Diluted earnings per share", statement: "income", unit: "per_share" },
        { id: "total_debt", label: "Total debt", statement: "balance", unit: "money" },
      ],
      periods: [{ start: "", end: "2017-09-30", label: "Year ended Sep 30, 2017", figures: {
        revenue: { ...base, value: 229_234e6, earlier: [{ value: 229_000e6, filed_on: "2017-11-03", form: "10-K", url }], notes: ["Look here"] },
        eps_diluted: { ...base, value: 2.3025, basis: "calculated", method: "Filed before a 4-for-1 split", original_value: 9.21 },
      } }],
    },
  };
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      posts.push(`${path} ${init.body ?? ""}`);
      if (failing) return Response.json({ detail: failing }, { status: 502 });
      if (path === "/api/listings") pages["/api/search?q="] = { listed: 5, has_email: true, results: [] };
      return Response.json(path === "/api/companies" ? { id: 1 } : {});
    }
    return path in pages ? Response.json(pages[path]) : Response.json({ detail: "Missing" }, { status: 404 });
  });
});
afterEach(cleanup);

const open = (path: string) =>
  render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);

test("searching by name, then downloading opens the company", async () => {
  open("/companies");
  await userEvent.type(screen.getByLabelText("Ticker or company name"), "apple");
  const ready = await screen.findByRole("link", { name: "Open Apple Hospitality" });
  expect(ready.getAttribute("href")).toBe("/companies/7");
  await userEvent.click(screen.getByRole("button", { name: "Download Apple Inc." }));
  await screen.findByRole("heading", { level: 1, name: "Apple Inc." });
  expect(posts).toEqual(['/api/companies {"ticker":"AAPL"}']);
});

test("a failed download gives the server's reason", async () => {
  open("/companies");
  failing = "The SEC is not answering.";
  await userEvent.type(screen.getByLabelText("Ticker or company name"), "apple");
  await userEvent.click(await screen.findByRole("button", { name: "Download Apple Inc." }));
  expect((await screen.findByRole("alert")).textContent).toBe(failing);
});

test("an empty company list explains itself, with and without an email", async () => {
  pages["/api/search?q="] = { listed: 0, has_email: false, results: [] };
  const first = open("/companies");
  await screen.findByRole("link", { name: "add a contact email in Settings" });
  first.unmount();
  pages["/api/search?q="] = { listed: 0, has_email: true, results: [] };
  open("/companies");
  await userEvent.click(await screen.findByRole("button", { name: "Download the company list" }));
  expect(posts).toEqual(["/api/listings "]);
});

test("overview shows date, source, warnings and reasons for gaps", async () => {
  open("/companies/1");
  await screen.findByText("$342.43");
  const main = screen.getByRole("main").textContent!;
  expect(main).toContain("Dec 23, 2026, from Alpaca. End of day, not live.");
  expect(main).toContain("down−1.23%");
  expect(main).toContain("Unavailable. No share count.");
  expect(main).toContain("Unavailable. No interest figure.");
  expect(main).toContain("A newer report is missing.");
  expect(main).toContain("27.6%");
  await userEvent.click(await screen.findByRole("button", { name: /Net margin/ }));
  const dialog = screen.getByRole("dialog", { name: "Net margin" });
  expect(dialog.textContent).toContain("Net income ÷ revenue");
  await userEvent.click(within(dialog).getByRole("button", { name: "Revenue" }));
  screen.getByRole("dialog", { name: "Revenue" });
});

test("metric warnings and the map link appear only when there is something to show", async () => {
  const first = open("/companies/1");
  await screen.findByText("$342.43");
  expect(screen.queryByText("Numbers that deserve a second look")).toBeNull();
  expect(screen.queryByRole("link", { name: /depends on/ })).toBeNull();
  first.unmount();
  pages["/api/companies/1/warnings"] = [{
    id: "warn_roe", title: "High return on equity, thin equity", because: "Equity was only 21.6% of assets.",
    check: "Look at debt.", sources: [{ label: "10-K", filed_on: "2026-02-13", url }],
  }];
  pages["/api/companies/1"] = { ...(pages["/api/companies/1"] as object), map_key: "aapl" };
  open("/companies/1");
  await screen.findByText("Numbers that deserve a second look");
  const main = screen.getByRole("main").textContent!;
  expect(main).toContain("Equity was only 21.6% of assets.");
  expect(main).toContain("10-K, filed Feb 13, 2026");
  expect(screen.getByRole("link", { name: /depends on/ }).getAttribute("href")).toBe("/connections?center=aapl");
});

test("chart is adjusted for splits and readable by keyboard", async () => {
  open("/companies/1");
  const chart = await screen.findByRole("slider");
  expect(chart.getAttribute("aria-valuetext")).toBe("Dec 23, 2026: $105.00");
  chart.focus();
  await userEvent.keyboard("{Home}");
  expect(chart.getAttribute("aria-valuetext")).toBe("Dec 21, 2026: $100.00");
  await userEvent.click(screen.getByRole("button", { name: "With dividends" }));
  screen.getByText(/Not adjusted for 1 spin-off/);
});

test("a figure shows its filing, versions and method; a gap says why", async () => {
  open("/companies/1?tab=financials");
  await userEvent.click(await screen.findByRole("button", { name: /^229,234\s*has notes$/ }));
  let dialog = screen.getByRole("dialog", { name: "Revenue" });
  expect(dialog.textContent).toContain("Reported by the company");
  expect(dialog.textContent).toContain("Nov 3, 2026");
  expect(dialog.textContent).toContain("229,000 USD million, filed Nov 3, 2017");
  expect(dialog.textContent).toContain("Look here.");
  expect(within(dialog).getAllByRole("link")[0].getAttribute("href")).toBe(url);
  await userEvent.click(within(dialog).getByRole("button", { name: "Close" }));
  await userEvent.click(screen.getByRole("button", { name: /^2.30\s*calculated$/ }));
  dialog = screen.getByRole("dialog");
  expect(dialog.textContent).toContain("Filed before a 4-for-1 split");
  expect(dialog.textContent).toContain("9.21 USD per share");
  await userEvent.click(within(dialog).getByRole("button", { name: "Close" }));
  await userEvent.click(screen.getByRole("button", { name: "Unavailable. Why?" }));
  expect(screen.getByRole("dialog").textContent).toContain("would be too small");
});

test("an unknown company says so", async () => {
  open("/companies/99");
  expect((await screen.findByRole("alert")).textContent).toContain("Missing");
});

test("time ranges are only offered when the data covers them", () => {
  const day = (d: string): PriceDay => [d, 1, 1, 1];
  const days = ["2026-09-01", "2026-11-20", "2026-11-23", "2026-11-24", "2026-12-23"].map(day);
  expect(ranges(days)).toEqual(["1M", "3M", "Max"]);
  // Starts from the close on the first day, so the change covers the full month.
  expect(slice(days, "1M")[0][0]).toBe("2026-11-23");
  expect(rangeStart("1M", "2026-03-31")).toBe("2026-02-28");
  expect(rangeStart("YTD", "2026-12-23")).toBe("2025-12-31");
});

test("axis steps are round and cover the data", () => {
  expect(ticks(98, 131)).toEqual([90, 100, 110, 120, 130, 140]);
  const flat = ticks(5, 5);
  expect(flat[0]).toBeLessThanOrEqual(5);
  expect(flat.at(-1)).toBeGreaterThan(5);
});

test("numbers", () => {
  expect(bigMoney(478_834e6, "USD")).toBe("$478.8 billion");
  expect(bigMoney(-1_109_340e6, "TWD")).toBe("−TWD 1.1 trillion");
  expect(bigMoney(999_960e6, "USD")).toBe("$1 trillion");
  expect(statementNumber(-1_124e6, "money")).toBe("−1,124");
  expect(statementNumber(0, "money")).toBe("0");
  expect(statementNumber(-0.001, "per_share")).toBe("0.00");
  expect(metricValue(1.4234, "percent", "USD")).toBe("142.3%");
  expect(metricValue(-13.08, "times", "USD")).toBe("−13.1×");
});
