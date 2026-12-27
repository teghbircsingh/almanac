import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import type { OutlookData } from "./api";
import { Outlook } from "./components/Outlook";

const check = (id: string, passed: boolean | null) => ({
  id, title: `Check ${id}`, rule: "The rule", passed, found: `Found ${id}.`,
  sources: [{ label: "10-K", filed_on: "2026-02-01", url: "https://www.sec.gov/x" }],
});
const base: OutlookData = {
  labels: {
    watchlist: "Watchlist: good business, high price", insufficient: "Insufficient evidence",
    mixed: "Mixed", research_priority: "Research priority",
  },
  long: {
    rating: "watchlist", lean: "hold", business: "strong",
    checks: [check("a", true), check("b", false), check("c", null)],
    price: { position: "high", price: { day: "2026-12-24", close: 133.23 }, bear: -5, base: 43.74, bull: 62.05, found: "$133.23 is above our bull case." },
    missing: null, for: ["Growth: good."], against: ["Price: high."], changes: ["A price below $43.74."], wait: "Our estimates vary.",
  },
  short: { rating: "mixed", checks: [check("trend", true)], swing: 0.136 },
  price_on: "2026-12-24", figures_to: "2026-10-24", old_price: false,
  tested: {
    title: "How the rules did", verdict: "They did not beat owning everything.",
    long: [{ label: "Leans buy", count: 1234, one_year: { ahead: 0.041, won: 7, of: 9 }, three_years: { ahead: -0.2, won: 1, of: 7 } }],
    short: [{ label: "Favorable", count: 50, three_months: { ahead: 0.003, won: 20, of: 39 } }], limits: ["Past only."],
  },
  past: [{ price_day: "2026-12-23", price: 131, long_term: "research_priority", lean: "hold", short_term: "mixed", since: null }],
};
afterEach(cleanup);
const show = async (data: OutlookData) => {
  vi.stubGlobal("fetch", async (url: string) => Response.json(url.endsWith("/outlook") ? data : []));
  render(<MemoryRouter><Outlook companyId={1} /></MemoryRouter>);
  await screen.findByText(/not personal advice/);
};

test("shows the lean, the rating, what it means and every check in words", async () => {
  await show(base);
  screen.getByText("Leans hold");
  screen.getByText("If you do not own it, read this as wait.");
  expect(document.body.textContent).toContain("1 of 2 known checks passed");
  for (const word of ["Yes", "No", "Unknown"]) expect(screen.getAllByText(word).length).toBeGreaterThan(0);
  expect(screen.getAllByRole("link", { name: "10-K" })[0].getAttribute("href")).toBe("https://www.sec.gov/x");
  screen.getByText("Below zero"); // a bear case under nothing is said in words
  screen.getByText("$62.05");
});

test("the test on past data is always shown, good or bad", async () => {
  await show(base);
  screen.getByText("They did not beat owning everything.");
  const table = within(screen.getByRole("region", { name: "Results on past data" }));
  expect(table.getByText("1,234")).toBeTruthy();
  expect(table.getAllByRole("row")[1].textContent).toContain("+4.1 pointsahead 7 of 9 times−20.0 pointsahead 1 of 7 times");
});

test("no rating gives the reason and no case for or against", async () => {
  await show({
    ...base, old_price: true, past: [],
    long: { ...base.long, rating: "insufficient", lean: null, business: null, missing: "Only 2 of the 5 checks have data." },
  });
  screen.getByText("Insufficient evidence");
  screen.getByText("Only 2 of the 5 checks have data.");
  expect(screen.queryByText("The case for and against")).toBeNull();
  expect(screen.queryByText("Leans hold")).toBeNull();
  screen.getByText(/more than two weeks old/);
  screen.getByText(/None yet/);
});

test("kept ratings say when it is too early to judge", async () => {
  await show(base);
  const table = within(screen.getByRole("region", { name: "Ratings kept so far" }));
  table.getByText("Too early");
  table.getByText("Research priority");
});
