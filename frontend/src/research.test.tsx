import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "./App";

const url = "https://www.sec.gov/Archives/x.htm";
const reading = { label: "Year ended Sep 26, 2026", end: "2026-09-26", value: 0.46, missing: null, form: "10-K", filed_on: "2026-11-03", url, restated: false };
const choices = {
  currency: "USD",
  measures: [
    { id: "gross_margin", unit: "percent", annual: reading, quarterly: null },
    { id: "revenue", unit: "money", annual: { ...reading, value: 400e9 }, quarterly: { ...reading, value: 100e9 } },
  ],
  points: { for: [{ text: "Revenue rose 11.7%.", sources: [{ label: "10-K", filed_on: "2026-11-03", url }] }], against: [] },
  valuations: [{ id: 4, name: "Careful", saved_at: "2026-12-20T18:00:00Z" }],
};
const version = {
  version: 1, made_at: "2026-12-20T18:00:00Z", stage: "researching", stage_label: "Researching", price: 100, price_day: "2026-12-19",
  summary: "First idea", horizon: "3_to_5", horizon_label: "3 to 5 years",
  for: [{ text: "Loyal buyers", from: "you", url: "https://example.com/a", sources: [] }], against: [],
  wrong_if: ["Sales fall twice"], expected: [], catalysts: [], questions: [], valuation: null, change_note: null, changed: [],
};
const assumption = {
  id: 9, made_at: "2026-12-20T18:00:00Z", statement: "Margin stays high", breaks: true, measure: "gross_margin", test: "at_least", level: 0.4,
  every: "annual", unit: "percent", start: reading, status: "contradicted", status_label: "Contradicted", by: "figures", why: "The newest report failed the test.",
  results: [{ ...reading, label: "Year ended Sep 25, 2027", end: "2027-09-25", value: 0.35, compared: 0.4, passed: false }], reviews: [],
};
const thesis = {
  id: 3, company_id: 1, name: "Apple Inc.", ticker: "AAPL", created_at: "2026-12-20T18:00:00Z", stage: "researching", stage_label: "Researching",
  currency: "USD", verdict: { id: "broken", label: "Thesis broken", text: "An assumption you called essential failed." },
  price: { then: 100, then_day: "2026-12-19", now: 120, now_day: "2026-12-24", change: 0.2 }, price_note: "The price rose while the thesis failed.",
  figures_to: "2027-09-25", versions: [version], assumptions: [assumption],
  timeline: [{ at: "2026-12-20", kind: "written", text: "First idea", version: 1, url: null }],
};
const row = { ...thesis, summary: "First idea", statuses: ["contradicted"] };
const entry = {
  id: 1, written_at: "2026-12-20T18:00:00Z", kind: "bought", day: "2026-12-10", ticker: "AAPL", name: "Apple Inc.", company_id: 1, thesis_id: null,
  price: 98, price_day: "2026-12-10", amount: "250.00", body: { why: "Cheap to me" }, days_late: 10, later: [], mistake: false,
};
const company = { id: 1, name: "Apple Inc.", ticker: "AAPL" };

let pages: Record<string, unknown>;
let replies: Record<string, unknown>;
let refuse: string | null;
let sent: { path: string; body: Record<string, any> }[];

beforeEach(() => {
  refuse = null;
  sent = [];
  pages = {
    "/api/theses": [row], "/api/theses/3": thesis, "/api/theses/choices/1": choices, "/api/companies": [company], "/api/journal": [entry],
    "/api/explain": [{ id: "gross_margin", title: "Gross margin", what: "", why: "", watch_out: "", formula: null, related: [] }],
  };
  replies = {};
  HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  HTMLDialogElement.prototype.close = function () { this.open = false; };
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      sent.push({ path, body: JSON.parse(String(init.body)) });
      if (refuse) return Response.json({ detail: refuse }, { status: 409 });
      return Response.json(replies[path] ?? thesis);
    }
    return path in pages ? Response.json(pages[path]) : Response.json({ detail: "Missing" }, { status: 404 });
  });
});
afterEach(cleanup);
const open = (path: string) => render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>);
const main = () => screen.getByRole("main").textContent!;

test("the list says where each thesis stands in words, apart from the price", async () => {
  open("/research");
  await screen.findByRole("link", { name: "Apple Inc." });
  expect(main()).toContain("Thesis broken");
  expect(main()).toContain("1 assumption.");
});

test("writing a thesis sends each part, with Almanac's points marked", async () => {
  open("/research?company=1");
  await userEvent.type(await screen.findByLabelText(/The idea/), "People stay");
  await userEvent.type(screen.getByLabelText("Evidence for, point 1"), "Loyal buyers");
  await userEvent.click(screen.getByText(/Points Almanac found/));
  await userEvent.click(screen.getByRole("button", { name: "Use: Revenue rose 11.7%." }));
  await userEvent.type(screen.getByLabelText(/One per line.*sales fall/), "Sales fall{enter}{enter}Margin drops ");
  await userEvent.selectOptions(screen.getByLabelText(/Valuation to keep/), "4");
  expect(main()).toContain("cannot be changed or deleted");
  await userEvent.click(screen.getByRole("button", { name: "Save thesis" }));
  await screen.findByRole("heading", { name: "Apple Inc. thesis" });
  expect(sent[0].path).toBe("/api/theses");
  expect(sent[0].body).toMatchObject({
    company_id: 1, summary: "People stay", stage: "researching", horizon: null, wrong_if: ["Sales fall", "Margin drops"], valuation: 4,
    evidence_for: [{ text: "Loyal buyers", origin: "you", url: null }, { text: "Revenue rose 11.7%.", origin: "almanac", url: null }], evidence_against: [],
  });
});

test("a refused save keeps everything you typed", async () => {
  refuse = "Say what would prove you wrong.";
  open("/research?company=1");
  await userEvent.type(await screen.findByLabelText(/The idea/), "People stay");
  await userEvent.type(screen.getByLabelText(/One per line.*sales fall/), "x");
  await userEvent.click(screen.getByRole("button", { name: "Save thesis" }));
  expect((await screen.findByRole("alert")).textContent).toBe(refuse);
  expect(screen.getByLabelText<HTMLTextAreaElement>(/The idea/).value).toBe("People stay");
});

test("the thesis page shows the evidence for a failed assumption with its filing", async () => {
  open("/research/theses/3");
  await screen.findByText("Margin stays high");
  const table = screen.getByRole("region", { name: "Evidence for: Margin stays high" });
  expect(table.textContent).toContain("35.0%");
  expect(table.textContent).toContain("40.0%");
  expect(table.textContent).toContain("No");
  expect(within(table).getByRole("link", { name: "10-K" }).getAttribute("href")).toBe(url);
  expect(main()).toContain("The price rose while the thesis failed.");
  expect(main()).toContain("None written. That is worth noticing.");
});

test("an update needs a reason, adds a version, and the first one can still be read", async () => {
  replies["/api/theses/3/versions"] = { ...thesis, versions: [version, { ...version, version: 2, summary: "Second idea", change_note: "New report",
    changed: [{ field: "The idea", added: ["Second idea"], removed: ["First idea"] }] }] };
  open("/research/theses/3");
  await userEvent.click(await screen.findByRole("button", { name: "Write an update" }));
  const why = await screen.findByLabelText<HTMLTextAreaElement>(/What changed, and why/);
  expect(why.required).toBe(true);
  await userEvent.type(why, "New report");
  await userEvent.click(screen.getByRole("button", { name: "Save this update" }));
  await screen.findByText("What changed");
  expect(sent[0].body).toMatchObject({ change_note: "New report", summary: "First idea", horizon: "3_to_5" });
  expect(sent[0].body.company_id).toBeUndefined();
  await userEvent.click(screen.getByRole("button", { name: "As first written" }));
  expect(screen.queryByText("What changed")).toBeNull();
  expect(main()).toContain("First idea");
});

test("an assumption is sent in the figure's own unit", async () => {
  open("/research/theses/3");
  await userEvent.click(await screen.findByRole("button", { name: "Add an assumption" }));
  await userEvent.type(await screen.findByLabelText(/What has to be true/), "Sales hold");
  await userEvent.selectOptions(screen.getByLabelText("Figure that tests it"), "revenue");
  await userEvent.type(screen.getByLabelText("Level"), "380000");
  await userEvent.selectOptions(screen.getByLabelText("Check"), "quarterly");
  const dialog = screen.getByRole("dialog");
  await userEvent.click(within(dialog).getByRole("button", { name: "Add assumption" }));
  expect(sent[0]).toEqual({ path: "/api/theses/3/assumptions", body: { statement: "Sales hold", breaks: false, measure: "revenue", test: "at_least", every: "quarterly", level: 380e9 } });
});

test("a percentage is typed as a percentage and sent as a fraction", async () => {
  open("/research/theses/3");
  await userEvent.click(await screen.findByRole("button", { name: "Add an assumption" }));
  await userEvent.type(await screen.findByLabelText(/What has to be true/), "Margin");
  await userEvent.selectOptions(screen.getByLabelText("Figure that tests it"), "gross_margin");
  await userEvent.type(screen.getByLabelText("Level"), "40");
  await userEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Add assumption" }));
  expect(sent[0].body).toMatchObject({ measure: "gross_margin", level: 0.4, every: "annual" });
});

test("the journal shows late entries and mistakes, and only adds to them", async () => {
  replies["/api/journal/1/additions"] = [{ ...entry, mistake: true, later: [{ id: 1, written_at: "2026-12-21T18:00:00Z", text: "Wrong day", mistake: true }] }];
  open("/research?tab=journal");
  await screen.findByText("Cheap to me");
  expect(main()).toContain("10 days afterwards");
  expect(main()).toContain("$250.00");
  await userEvent.click(screen.getByRole("button", { name: /Add to the entry/ }));
  const dialog = screen.getByRole("dialog");
  await userEvent.type(within(dialog).getByRole("textbox"), "Wrong day");
  await userEvent.click(within(dialog).getByRole("checkbox"));
  await userEvent.click(within(dialog).getByRole("button", { name: "Add" }));
  await screen.findByText("You marked this as a mistake");
  expect(sent[0].body).toEqual({ text: "Wrong day", mistake: true });
  expect(main()).toContain("Cheap to me");
});

test("a journal entry can point to its thesis, and an amount loses its commas", async () => {
  replies["/api/journal"] = [entry];
  open("/research?tab=journal&ticker=AAPL&thesis=3");
  const pick = await screen.findByLabelText<HTMLSelectElement>("Thesis behind it");
  expect(pick.value).toBe("3");
  await userEvent.type(screen.getByLabelText(/Amount in dollars/), "$1,250.50");
  await userEvent.type(screen.getByLabelText("Why did you buy?"), "Reasons");
  await userEvent.click(screen.getByRole("button", { name: "Save entry" }));
  expect(sent[0].body).toMatchObject({ kind: "bought", ticker: "AAPL", thesis_id: 3, amount: "1250.50", why: "Reasons", feeling: null });
});
