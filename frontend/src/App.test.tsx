import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { App } from "./App";
import { Change } from "./components/ui";
import { gigabytes, greeting, marketSentence } from "./format";

const responses: Record<string, unknown> = {
  "/api/market": {
    is_open: false,
    changes_at: "2099-12-28T09:30:00-05:00",
    early_close: true,
    holiday: null,
  },
  "/api/settings": { display_name: "Sam", sec_contact_email: "", cash_rate: "" },
  "/api/status": {
    version: "0.1.0",
    storage: {
      app_bytes: 3e8,
      app_limit_bytes: 4.5 * 1024 ** 3,
      free_bytes: 11 * 1024 ** 3,
      downloads_allowed: true,
      message: "Storage is healthy.",
    },
    last_backup_at: null,
    backup_count: 0,
    sources: [],
  },
};
responses["/api/companies"] = [
  { id: 1, name: "Example Co", ticker: "EXM", facts_updated_at: null, last_price_on: "2026-12-23", fact_count: 1234 },
];
responses["/api/keys/alpaca"] = { saved: false };
responses["/api/portfolios"] = [];
responses["/api/explain"] = [];
responses["/api/vault"] = { connected: false, suggested: "~/Almanac Vault" };
const calls: [string, RequestInit | undefined][] = [];
let offline = false;
let rejectSave = false;

beforeEach(() => {
  offline = rejectSave = false;
  calls.length = 0;
  vi.stubGlobal("scrollTo", () => {});
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    calls.push([url, init]);
    if (offline) throw new TypeError("network");
    if (rejectSave && init?.method === "PUT") {
      return Response.json({ detail: [{ msg: "Value error, Enter a valid email" }] }, { status: 422 });
    }
    return Response.json(init?.body ? JSON.parse(String(init.body)) : responses[url]);
  });
});
afterEach(cleanup);

const open = (path: string) =>
  render(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );

test("home greets by name and shows scheduled market hours", async () => {
  open("/");
  await screen.findByRole("heading", { level: 1, name: /, Sam$/ });
  await screen.findByText(/Closed · opens Monday at 9:30 AM ET/);
});

test("home explains when the server is unreachable, and recovers", async () => {
  offline = true;
  open("/");
  const alerts = await screen.findAllByRole("alert");
  expect(alerts[0].textContent).toContain("isn't responding");
  offline = false;
  for (const retry of screen.getAllByRole("button", { name: "Try again" })) await userEvent.click(retry);
  await screen.findByText("Add your name");
  await screen.findByText(/Nothing here yet/);
});

test.each(["discover", "markets", "options", "research"])(
  "%s says it is not built and shows no money or percentages",
  (path) => {
    open(`/${path}`);
    const main = screen.getByRole("main");
    expect(main.textContent).toContain("Nothing on this page is live");
    expect(main.textContent).not.toMatch(/[$%]/);
  },
);

test("navigation marks the current page and moves focus to its heading", async () => {
  open("/");
  await userEvent.click(screen.getByRole("link", { name: "Portfolio" }));
  expect(screen.getByRole("link", { name: "Portfolio" }).getAttribute("aria-current")).toBe("page");
  expect(document.activeElement).toBe(screen.getByRole("heading", { level: 1 }));
  expect(document.title).toBe("Portfolio · Almanac");
});

test("menu closes with Escape and returns focus", async () => {
  open("/research");
  const toggle = screen.getByRole("button", { name: "Open menu" });
  await userEvent.click(toggle);
  expect(toggle.getAttribute("aria-expanded")).toBe("true");
  await userEvent.keyboard("{Escape}");
  expect(toggle.getAttribute("aria-expanded")).toBe("false");
  expect(document.activeElement).toBe(toggle);
});

test("settings save, and show the server's reason when rejected", async () => {
  open("/settings");
  const name = await screen.findByLabelText("Your name");
  await userEvent.clear(name);
  await userEvent.type(name, "Alex");
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await screen.findByText("Saved.");
  const put = calls.find(([, init]) => init?.method === "PUT")!;
  expect(JSON.parse(String(put[1]!.body)).display_name).toBe("Alex");
  rejectSave = true;
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await screen.findByText("Enter a valid email");
});

test("company data shows its size, price date and any missing prices", async () => {
  open("/settings");
  await screen.findByText(/End-of-day prices to Dec 23, 2026/);
  await screen.findByText("1,234");
  await userEvent.type(screen.getByLabelText("Ticker"), "exm");
  await userEvent.click(screen.getByRole("button", { name: "Download" }));
  await screen.findByText(/financials are up to date/);
  const post = calls.find(([url, init]) => url === "/api/companies" && init?.method === "POST")!;
  expect(JSON.parse(String(post[1]!.body))).toEqual({ ticker: "exm" });
});

test("price keys are hidden while typing, sent once, then cleared", async () => {
  open("/settings");
  const secret = (await screen.findByLabelText("Secret key")) as HTMLInputElement;
  expect(secret.type).toBe("password");
  await userEvent.type(screen.getByLabelText("Key ID"), "TESTKEY");
  await userEvent.type(secret, "testsecret");
  rejectSave = true;
  await userEvent.click(screen.getByRole("button", { name: "Test and save" }));
  await screen.findByText("Enter a valid email");
  rejectSave = false;
  await userEvent.click(screen.getByRole("button", { name: "Test and save" }));
  await screen.findByText("Keys tested and saved in your Keychain.");
  expect(document.body.innerHTML).not.toContain("testsecret");
});

test("direction never relies on colour", () => {
  const { container } = render(
    <>
      <Change percent={1.234} />
      <Change percent={-1.234} />
      <Change percent={-0.001} />
    </>,
  );
  expect(container.textContent).toBe("up+1.23%down−1.23%unchanged0.00%");
});

test("formatting", () => {
  expect(greeting(new Date(2026, 0, 1, 4), "")).toBe("Good evening");
  expect(greeting(new Date(2026, 0, 1, 9), "Sam")).toBe("Good morning, Sam");
  expect(greeting(new Date(2026, 0, 1, 12), "Sam")).toBe("Good afternoon, Sam");
  expect(gigabytes(5e7)).toBe("48 MB");
  expect(gigabytes(4.5 * 1024 ** 3)).toBe("4.5 GB");
  const base = { is_open: true, early_close: true, holiday: null };
  expect(
    marketSentence({ ...base, changes_at: "2026-12-24T13:00:00-05:00" }, new Date()),
  ).toBe("Open until 1:00 PM ET (early close)");
  expect(
    marketSentence(
      { is_open: false, early_close: false, holiday: "Christmas", changes_at: "2099-12-28T09:30:00-05:00" },
      new Date("2026-12-25T12:00:00-05:00"),
    ),
  ).toBe("Closed for Christmas · opens Monday at 9:30 AM ET");
  expect(
    marketSentence(
      { is_open: false, early_close: false, holiday: null, changes_at: "2026-12-23T09:30:00-05:00" },
      new Date("2026-12-23T08:00:00-05:00"),
    ),
  ).toBe("Closed · opens today at 9:30 AM ET");
});
