import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Vault } from "./components/Vault";

const note = { id: "almanac-a", name: "Alpha", type: "company", problem: null,
  updated_at: "2026-12-27T10:00:00Z", url: "obsidian://open?path=%2Fv%2FAlpha.md" };
const connected = {
  connected: true, path: "/v", paused: false, amounts: false, last_sync_at: "2026-12-27T10:00:00Z",
  last_error: null, last_result: { created: 1, updated: 2, unchanged: 3, problems: [] },
  notes: 6, bytes: 9000, recent: [note], deleted: [], held: [], conflicts: [],
  home_url: "obsidian://open?path=%2Fv%2FStart.md",
};
const preview = {
  path: "/v", problem: null, known: false, cloud: null,
  folders: [{ name: "02 Companies", notes: 4 }],
  samples: [{ path: "02 Companies/Alpha.md", text: "# Alpha" }],
};
let answers: Record<string, unknown>;
let calls: [string, unknown][];

beforeEach(() => {
  calls = [];
  answers = { "/api/vault": { connected: false, suggested: "~/Almanac Vault" },
    "/api/vault/preview": preview };
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    calls.push([url, init?.body ? JSON.parse(String(init.body)) : null]);
    return Response.json(answers[url] ?? connected);
  });
});
afterEach(cleanup);

test("nothing is connected before a preview, and samples are labelled", async () => {
  render(<Vault />);
  expect((await screen.findByLabelText("Folder for the new vault")).getAttribute("value")).toBe(
    "~/Almanac Vault",
  );
  expect(screen.queryByRole("button", { name: /Connect/ })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Preview" }));
  await screen.findByText("Sample: 02 Companies/Alpha.md");
  await userEvent.click(screen.getByRole("button", { name: /Connect/ }));
  await screen.findByText(/1 new, 2 updated, 3 unchanged/);
  expect(calls.at(-1)).toEqual(["/api/vault/connect", { path: "/v", accept_cloud: false }]);
});

test("a cloud folder must be accepted first, and a refused folder cannot be used", async () => {
  answers["/api/vault/preview"] = { ...preview, cloud: "This folder is in iCloud Drive." };
  render(<Vault />);
  await userEvent.click(await screen.findByRole("button", { name: "Preview" }));
  const connect = await screen.findByRole<HTMLButtonElement>("button", { name: /Connect/ });
  expect(connect.disabled).toBe(true);
  await userEvent.click(screen.getByRole("checkbox"));
  expect(connect.disabled).toBe(false);

  answers["/api/vault/preview"] = { ...preview, problem: "That folder is not empty." };
  await userEvent.click(screen.getByRole("button", { name: "Preview" }));
  expect((await screen.findByRole("alert")).textContent).toBe("That folder is not empty.");
  expect(screen.queryByRole("button", { name: /Connect/ })).toBeNull();
});

test("conflicts, deleted notes and pausing", async () => {
  answers["/api/vault"] = {
    ...connected,
    deleted: [{ ...note, name: "Beta" }],
    conflicts: [{ id: 7, name: "Alpha", block: "past-results", yours: "mine", almanac: "theirs" }],
  };
  render(<Vault />);
  await userEvent.click(await screen.findByText("Alpha: past results"));
  await userEvent.click(screen.getByRole("button", { name: "Use Almanac's" }));
  expect(calls.at(-1)).toEqual(["/api/vault/conflicts/7", { keep: "almanac" }]);
  cleanup();
  render(<Vault />);
  await userEvent.click(await screen.findByRole("button", { name: "Recreate Beta" }));
  expect(calls.at(-1)?.[0]).toBe("/api/vault/notes/almanac-a/recreate");
  await userEvent.click(screen.getByRole("button", { name: "Pause syncing" }));
  expect(calls.at(-1)).toEqual(["/api/vault/paused", { paused: true }]);
  await userEvent.click(screen.getByLabelText(/Include the dollar amounts/));
  expect(calls.at(-1)).toEqual(["/api/vault/amounts", { include: true }]);
});
