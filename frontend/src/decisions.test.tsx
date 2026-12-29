import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "./App";

const done = { state: "done", missing: null, from: "2025-01-06", to: "2025-02-06", value: 0.3, market: 0.1, difference: 0.2, market_missing: null };
const now = { from: "2025-01-06", to: "2026-12-24", value: 0.8, market: 0.25, difference: 0.55, market_missing: null, worth: 1800, market_worth: 1250 };
const decision = {
  id: 7, written_at: "2025-01-06T18:00:00Z", kind: "passed", day: "2025-01-06", ticker: "AAPL", name: "Apple Inc.", company_id: 1, thesis_id: null,
  hold_months: 18, price: 100, price_day: "2025-01-06", amount: "1000", body: { why: "Too dear for me", drew: "Loyal buyers" }, days_late: null, later: [], mistake: false,
  plan: "18 months", prices_to: "2026-12-24", spin_offs: 0, due_on: "2026-07-06", due: true, reviews: [] as unknown[],
  after: {
    missing: null, start: { day: "2025-01-06", close: 100 }, so_far: now,
    rows: [
      { id: "month_1", label: "1 month", target: "2025-02-06", planned: false, ...done },
      { id: "year_1", label: "1 year", target: "2026-01-06", planned: false, state: "missing", missing: "Prices on this Mac end on 2025-12-01." },
      { id: "plan", label: "18 months", target: "2026-07-06", planned: true, state: "waiting", missing: null },
    ],
  },
  fund: { ticker: "SPY", name: "Fund" }, lessons: [] as unknown[],
};
const review = {
  id: 1, written_at: "2026-12-26T18:00:00Z", quality: "reasonable", quality_label: "Reasonable", luck: "luck", luck_label: "Mostly luck, or events nobody could know",
  body: { why: "I had read the report" }, result: now, apart: "One result is no reason to change how you decide.",
};
const lesson = {
  id: 2, written_at: "2026-12-26T18:00:00Z", topic: "patience", topic_label: "Patience and timing", text: "Wait a day", next_time: "Sleep on it",
  entry: { id: 7, kind: "passed", day: "2025-01-06", ticker: "AAPL" }, notes: [], retired: false,
};

let pages: Record<string, unknown>;
let replies: Record<string, unknown>;
let sent: { path: string; body: Record<string, any> | null }[];
beforeEach(() => {
  sent = [];
  replies = {};
  pages = { "/api/decisions": [decision], "/api/decisions/7": decision, "/api/lessons": [lesson], "/api/journal": [], "/api/companies": [], "/api/theses": [], "/api/explain": [] };
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      sent.push({ path, body: init.body ? JSON.parse(String(init.body)) : null });
      return path in replies ? Response.json(replies[path]) : Response.json({ detail: "Refused" }, { status: 409 });
    }
    return path in pages ? Response.json(pages[path]) : Response.json({ detail: "Missing" }, { status: 404 });
  });
});
afterEach(cleanup);
const open = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
const main = () => screen.getByRole("main").textContent!;

test("the watchlist shows reasons, and no gain before the decision is judged", async () => {
  open("/research?tab=watchlist");
  await screen.findByRole("link", { name: "Apple Inc." });
  expect(main()).toContain("Too dear for me");
  expect(main()).toContain("Ready for a look back");
  expect(main()).toContain("Results are in for 1 month");
  expect(main()).not.toContain("80.00%");
});

test("after a look back the list shows the result beside the market", async () => {
  pages["/api/decisions"] = [{ ...decision, due: false, reviews: [review] }];
  open("/research?tab=watchlist");
  await screen.findByRole("link", { name: "Apple Inc." });
  expect(main()).toContain("80.00%");
  expect(main()).toContain("25.00%");
  expect(main()).toContain("Decision judged: reasonable");
});

test("the result stays folded until the decision is judged, and both answers are sent", async () => {
  replies["/api/decisions/7/reviews"] = { ...decision, due: false, reviews: [review] };
  open("/research/decisions/7");
  await screen.findByText("Too dear for me");
  expect(main()).not.toContain("80.00%");
  await userEvent.click(screen.getByRole("button", { name: "Look back at this decision" }));
  const show = screen.getByRole<HTMLButtonElement>("button", { name: "Show what followed" });
  expect(show.disabled).toBe(true);
  expect(screen.queryByRole("button", { name: "Save this look back" })).toBeNull();
  await userEvent.click(screen.getByRole("radio", { name: /^Reasonable/ }));
  await userEvent.type(screen.getByLabelText("Why I judge the decision this way"), "I had read the report");
  await userEvent.click(show);
  expect(main()).toContain("80.00%");
  await userEvent.click(screen.getByRole("radio", { name: /Mostly luck/ }));
  await userEvent.type(screen.getByLabelText("What did I miss?"), "A launch");
  await userEvent.click(screen.getByRole("button", { name: "Save this look back" }));
  await screen.findByText("One result is no reason to change how you decide.");
  expect(main()).toContain("You have looked back at this one.");
  expect(sent[0].body).toEqual({
    quality: "reasonable", luck: "luck", why: "I had read the report", missed: "A launch",
    reasoning: null, ignored: null, drivers: null, company: null, case: null, again: null,
  });
});

test("done, missing and waiting results read differently", async () => {
  open("/research/decisions/7");
  await userEvent.click(await screen.findByRole("button", { name: "Show it anyway" }));
  const table = screen.getByRole("region", { name: "Results over time" });
  const row = (name: RegExp) => within(table).getByRole("row", { name }).textContent!;
  expect(row(/^1 month/)).toContain("20.0 points ahead");
  expect(row(/^1 year/)).toContain("Unavailable. Prices on this Mac end on 2025-12-01.");
  expect(row(/^18 months/)).toContain("Your plan");
  expect(row(/^18 months/)).toContain("Not yet. Due Jul 6, 2026.");
  expect(main()).toContain("The imagined $1,000.00 would be $1,800.00 in AAPL, or $1,250.00 in SPY");
});

test("without the market fund the comparison is unavailable, not zero", async () => {
  const gone = { ...now, market: null, difference: null, market_missing: "Prices of SPY are not on this Mac.", market_worth: null };
  pages["/api/decisions/7"] = { ...decision, after: { ...decision.after, rows: [], so_far: gone } };
  open("/research/decisions/7");
  await userEvent.click(await screen.findByRole("button", { name: "Show it anyway" }));
  const table = screen.getByRole("region", { name: "Results over time" });
  expect(table.textContent).toContain("Prices of SPY are not on this Mac.");
  expect(table.textContent).toContain("Unavailable");
});

test("a refused look back keeps what you typed", async () => {
  open("/research/decisions/7");
  await userEvent.click(await screen.findByRole("button", { name: "Look back at this decision" }));
  await userEvent.click(screen.getByRole("radio", { name: /^Weak/ }));
  await userEvent.type(screen.getByLabelText("Why I judge the decision this way"), "Rushed");
  await userEvent.click(screen.getByRole("button", { name: "Show what followed" }));
  await userEvent.click(screen.getByRole("radio", { name: /Too early/ }));
  await userEvent.click(screen.getByRole("button", { name: "Save this look back" }));
  expect((await screen.findByRole("alert")).textContent).toBe("Refused");
  expect(screen.getByLabelText<HTMLTextAreaElement>("Why I judge the decision this way").value).toBe("Rushed");
});

test("passing on a company asks for both sides, a plan and an imagined amount", async () => {
  replies["/api/journal"] = [];
  open("/research?tab=journal&kind=passed&ticker=AAPL");
  await screen.findByText(/Read your lessons first \(1\)/);
  await userEvent.type(screen.getByLabelText(/What drew me to it/), "Loyal buyers");
  await userEvent.type(screen.getByLabelText("Why did you pass?"), "Too dear");
  await userEvent.type(screen.getByLabelText(/Imagined amount/), "1,000");
  await userEvent.selectOptions(screen.getByLabelText("How long before I look back"), "24");
  await userEvent.click(screen.getByRole("button", { name: "Save entry" }));
  expect(sent[0].body).toMatchObject({ kind: "passed", ticker: "AAPL", hold_months: 24, amount: "1000", drew: "Loyal buyers", why: "Too dear" });
});

test("a lesson is saved with its decision, and can be retired but not removed", async () => {
  replies["/api/lessons"] = [lesson];
  open("/research/decisions/7");
  await userEvent.click(await screen.findByRole("button", { name: "Write a lesson" }));
  await userEvent.type(screen.getByLabelText(/What did you learn/), "Wait a day");
  await userEvent.selectOptions(screen.getByLabelText("Subject"), "patience");
  await userEvent.click(screen.getByRole("button", { name: "Save lesson" }));
  await screen.findByText("Sleep on it");
  expect(sent[0].body).toEqual({ topic: "patience", text: "Wait a day", next_time: null, entry_id: 7 });
  replies["/api/lessons/2/notes"] = [{ ...lesson, retired: true, notes: [{ id: 1, written_at: "2026-12-27T18:00:00Z", text: "Not always", retired: true }] }];
  await userEvent.click(screen.getByRole("button", { name: /Add to the lesson/ }));
  const dialog = screen.getByRole("dialog");
  await userEvent.type(within(dialog).getByRole("textbox"), "Not always");
  await userEvent.click(within(dialog).getByRole("checkbox"));
  await userEvent.click(within(dialog).getByRole("button", { name: "Add" }));
  await screen.findByText("No longer true for you");
  expect(main()).toContain("Wait a day");
});
