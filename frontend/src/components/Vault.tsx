import { type FormEvent, useState } from "react";
import { request, useApi, type VaultPreview, type VaultStatus } from "../api";
import { dateTime } from "../format";
import { field } from "./data";
import { Badge, Button, Card, Loading, Problem } from "./ui";

type Connected = Extract<VaultStatus, { connected: true }>;
type Run = (path: string, method: string, body?: unknown) => Promise<void>;

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const box = "mt-2 max-h-72 overflow-auto whitespace-pre-wrap wrap-anywhere rounded-xl bg-ivory p-4 text-sm";

/** Shows what would be written before anything is. */
function Connect({ suggested, busy, run }: { suggested: string; busy: boolean; run: Run }) {
  const [path, setPath] = useState(suggested);
  const [seen, setSeen] = useState<VaultPreview | null>(null);
  const [looking, setLooking] = useState(false);
  const [error, setError] = useState("");
  const [accepted, setAccepted] = useState(false);

  async function look(event: FormEvent) {
    event.preventDefault();
    setLooking(true);
    setError("");
    setAccepted(false);
    try {
      setSeen(await request<VaultPreview>("vault/preview", "POST", { path }));
    } catch (problem) {
      setSeen(null);
      setError((problem as Error).message);
    } finally {
      setLooking(false);
    }
  }

  return (
    <div className="space-y-5">
      <p className="max-w-2xl text-muted">
        Almanac can keep your research as notes in Obsidian. It needs a new, empty folder of its
        own, so your existing vaults are never touched.
      </p>
      <form onSubmit={look} className="flex max-w-2xl flex-wrap items-end gap-3">
        <label className="min-w-64 flex-1 font-medium">
          Folder for the new vault
          <input
            className={field}
            value={path}
            spellCheck={false}
            onChange={(e) => {
              setPath(e.target.value);
              setSeen(null);
            }}
          />
        </label>
        <Button type="submit" tone="quiet" disabled={looking || !path.trim()}>
          {looking ? "Checking…" : "Preview"}
        </Button>
      </form>
      {(error || seen?.problem) && (
        <p role="alert" className="text-negative">
          {error || seen?.problem}
        </p>
      )}
      {seen && !seen.problem && (
        <div className="space-y-4">
          <p>
            {seen.known ? "This is an Almanac vault. " : "Nothing has been written yet. "}
            Almanac would keep these notes in <span className="break-all">{seen.path}</span>:
          </p>
          <ul className="text-muted">
            {seen.folders.map((f) => (
              <li key={f.name}>
                {f.name}: {count(f.notes, "note")}
              </li>
            ))}
          </ul>
          <div>
            <p className="font-medium">Samples of each kind</p>
            {seen.samples.map((s) => (
              <details key={s.path} className="border-b border-line py-2">
                <summary className="cursor-pointer py-1">Sample: {s.path}</summary>
                <pre className={box}>{s.text}</pre>
              </details>
            ))}
          </div>
          <p className="text-muted">
            Your theses and journal are copied as you wrote them, without dollar amounts. Portfolio
            values, your email and your keys are never included. Almanac cannot tell
            whether you use Obsidian Sync. If you switch it on, these notes leave this Mac.
          </p>
          {seen.cloud && (
            <label className="flex items-start gap-3">
              <input
                type="checkbox"
                className="mt-1.5 size-4"
                checked={accepted}
                onChange={(e) => setAccepted(e.target.checked)}
              />
              <span>
                <strong>Warning:</strong> {seen.cloud} I accept this.
              </span>
            </label>
          )}
          <Button
            disabled={busy || (!!seen.cloud && !accepted)}
            onClick={() =>
              run("vault/connect", "POST", { path: seen.path, accept_cloud: accepted })
            }
          >
            {busy ? "Connecting…" : "Connect and write the notes"}
          </Button>
        </div>
      )}
    </div>
  );
}

function Conflicts({ vault, busy, run }: { vault: Connected; busy: boolean; run: Run }) {
  if (!vault.conflicts.length) return null;
  return (
    <section>
      <h3 className="font-medium">You edited text that Almanac wrote</h3>
      <p className="text-muted">
        Your version is still in the note. Using Almanac's moves yours to the end of the note.
      </p>
      {vault.conflicts.map((c) => (
        <details key={c.id} className="border-b border-line py-2">
          <summary className="cursor-pointer py-1">
            {c.name}: {c.block.replaceAll("-", " ")}
          </summary>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div className="min-w-0">
              <p className="text-sm font-medium">Yours</p>
              <pre className={box}>{c.yours}</pre>
            </div>
            <div className="min-w-0">
              <p className="text-sm font-medium">Almanac's</p>
              <pre className={box}>{c.almanac}</pre>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap gap-3">
            <Button
              tone="quiet"
              disabled={busy}
              onClick={() => run(`vault/conflicts/${c.id}`, "POST", { keep: "yours" })}
            >
              Keep mine, stop updating it
            </Button>
            <Button
              tone="quiet"
              disabled={busy}
              onClick={() => run(`vault/conflicts/${c.id}`, "POST", { keep: "almanac" })}
            >
              Use Almanac's
            </Button>
          </div>
        </details>
      ))}
    </section>
  );
}

function Panel({ vault, busy, run }: { vault: Connected; busy: boolean; run: Run }) {
  const last = vault.last_result;
  return (
    <div className="space-y-6">
      <div>
        <p className="break-all font-medium">{vault.path}</p>
        <p className="text-muted">
          <span className="figures">{count(vault.notes, "note")}</span>, about{" "}
          <span className="figures">{Math.ceil(vault.bytes / 1024)} KB</span>.{" "}
          {vault.last_sync_at ? `Last synced ${dateTime(vault.last_sync_at)}` : "Not synced yet"}
          {last && `: ${last.created} new, ${last.updated} updated, ${last.unchanged} unchanged`}.
        </p>
        {vault.last_error && <p className="text-negative">Last problem: {vault.last_error}</p>}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button disabled={busy || vault.paused} onClick={() => run("vault/sync", "POST")}>
          {busy ? "Working…" : "Sync now"}
        </Button>
        <Button
          tone="quiet"
          disabled={busy}
          onClick={() => run("vault/paused", "PUT", { paused: !vault.paused })}
        >
          {vault.paused ? "Resume syncing" : "Pause syncing"}
        </Button>
        {vault.home_url && (
          <a href={vault.home_url} className="px-2 underline underline-offset-4">
            Open in Obsidian
          </a>
        )}
      </div>
      <p className="text-sm text-muted">
        The first time, choose "Open folder as vault" in Obsidian and pick this folder. The link
        works after that.
      </p>
      <Conflicts vault={vault} busy={busy} run={run} />
      {!!vault.held.length && (
        <section>
          <h3 className="font-medium">Left alone</h3>
          <ul className="text-muted">
            {vault.held.map((n) => (
              <li key={n.id}>
                {n.name}: {n.problem}
              </li>
            ))}
          </ul>
        </section>
      )}
      {!!vault.deleted.length && (
        <section>
          <h3 className="font-medium">Notes you deleted</h3>
          <ul className="divide-y divide-line">
            {vault.deleted.map((n) => (
              <li key={n.id} className="flex items-center justify-between gap-4 py-2">
                {n.name}
                <Button
                  tone="quiet"
                  disabled={busy}
                  aria-label={`Recreate ${n.name}`}
                  onClick={() => run(`vault/notes/${n.id}/recreate`, "POST")}
                >
                  Recreate
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {!!vault.recent.length && (
        <section>
          <h3 className="font-medium">Written most recently</h3>
          <ul className="text-muted">
            {vault.recent.map((n) => (
              <li key={n.id}>
                <a href={n.url} className="underline underline-offset-4">
                  {n.name}
                </a>
                , {dateTime(n.updated_at)}
              </li>
            ))}
          </ul>
        </section>
      )}
      <p className="text-muted">
        Notes update when Almanac starts, after a download, when you write in Research, and when you choose Sync now. All of
        them are made from templates, with no AI. Theses and journal entries are copied as you wrote
        them. Portfolio values are left out.
      </p>
      <label className="flex items-start gap-3">
        <input
          type="checkbox"
          className="mt-1.5 size-4"
          checked={vault.amounts}
          disabled={busy}
          onChange={(e) => run("vault/amounts", "PUT", { include: e.target.checked })}
        />
        <span>
          Include the dollar amounts of journal entries
          <span className="block text-sm text-muted">
            Off by default. The notes follow within about ten seconds. An amount you type inside your
            own text is copied either way.
          </span>
        </span>
      </label>
      <Button tone="quiet" disabled={busy} onClick={() => run("vault/disconnect", "POST")}>
        Disconnect, and keep the notes
      </Button>
    </div>
  );
}

export function Vault() {
  const vault = useApi<VaultStatus>("vault");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const run: Run = async (path, method, body) => {
    setBusy(true);
    setError("");
    try {
      vault.setData(await request<VaultStatus>(path, method, body));
    } catch (problem) {
      setError((problem as Error).message);
      await vault.reload();
    } finally {
      setBusy(false);
    }
  };

  const state = vault.data?.connected && (
    <Badge tone={vault.data.paused || vault.data.last_error ? "warn" : "good"}>
      {vault.data.paused ? "Paused" : vault.data.last_error ? "Needs attention" : "Connected"}
    </Badge>
  );
  return (
    <Card title="Obsidian vault" aside={state || "Optional"}>
      {vault.error && !vault.data && <Problem message={vault.error} onRetry={vault.reload} />}
      {!vault.error && !vault.data && <Loading label="Checking the vault…" />}
      {error && (
        <p role="alert" className="mb-4 text-negative">
          {error}
        </p>
      )}
      {vault.data?.connected === false && (
        <Connect suggested={vault.data.suggested} busy={busy} run={run} />
      )}
      {vault.data?.connected && <Panel vault={vault.data} busy={busy} run={run} />}
    </Card>
  );
}
