import { type FormEvent, useState } from "react";
import { Link } from "react-router";
import { request, type Settings as Saved, type Status, useApi } from "../api";
import { Companies, field, PriceKeys } from "../components/data";
import { Vault } from "../components/Vault";
import { Badge, Button, Card, Loading, Page, Problem } from "../components/ui";
import { dateTime, gigabytes } from "../format";

function Profile({ saved, onSaved }: { saved: Saved; onSaved: (s: Saved) => void }) {
  const [form, setForm] = useState(saved);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string } | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setResult(null);
    try {
      const next = await request<Saved>("settings", "PUT", form);
      setForm(next);
      onSaved(next);
      setResult({ ok: true, text: "Saved." });
    } catch (error) {
      setResult({ ok: false, text: (error as Error).message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="max-w-lg space-y-5">
      <label className="block font-medium">
        Your name
        <input
          className={field}
          maxLength={40}
          autoComplete="given-name"
          value={form.display_name}
          onChange={(e) => setForm({ ...form, display_name: e.target.value })}
        />
      </label>
      <div>
        <label className="block font-medium">
          Contact email for the SEC
          <input
            className={field}
            type="email"
            autoComplete="email"
            aria-describedby="email-help"
            value={form.sec_contact_email}
            onChange={(e) => setForm({ ...form, sec_contact_email: e.target.value })}
          />
        </label>
        <p id="email-help" className="mt-2 text-sm text-muted">
          Stored on this Mac and sent only to sec.gov, whose rules ask who is downloading.
        </p>
      </div>
      <div className="flex items-center gap-4">
        <Button type="submit" disabled={busy}>
          {busy ? "Saving…" : "Save"}
        </Button>
        <p role="status" className={result?.ok ? "text-positive" : "text-negative"}>
          {result?.text}
        </p>
      </div>
    </form>
  );
}

export function Settings() {
  const settings = useApi<Saved>("settings");
  const status = useApi<Status>("status");
  const [backup, setBackup] = useState<{ busy: boolean; text: string }>({ busy: false, text: "" });

  async function backUp() {
    setBackup({ busy: true, text: "" });
    try {
      await request("backups", "POST");
      await status.reload();
      setBackup({ busy: false, text: "Backup saved and checked." });
    } catch (error) {
      setBackup({ busy: false, text: (error as Error).message });
    }
  }

  return (
    <Page title="Settings" intro="Saved on this Mac, not in the cloud.">
      <div className="space-y-6">
        <Card title="About you">
          {settings.data ? (
            <Profile saved={settings.data} onSaved={settings.setData} />
          ) : settings.error ? (
            <Problem message={settings.error} onRetry={settings.reload} />
          ) : (
            <Loading label="Loading settings…" />
          )}
        </Card>

        <Companies onChanged={status.reload} />
        <PriceKeys onChanged={status.reload} />
        <Vault />

        {status.error && !status.data && (
          <Problem message={status.error} onRetry={status.reload} />
        )}
        {!status.error && !status.data && <Loading label="Checking your Mac…" />}
        {status.data && (
          <>
            <Card title="Storage and backups">
              <p>
                Using{" "}
                <span className="figures font-medium">
                  {gigabytes(status.data.storage.app_bytes)}
                </span>{" "}
                of {gigabytes(status.data.storage.app_limit_bytes)}. {status.data.storage.message}
              </p>
              <p className="mt-1 text-muted">
                {status.data.last_backup_at
                  ? `Last backup ${dateTime(status.data.last_backup_at)}. ${status.data.backup_count} kept.`
                  : "No backups yet."}{" "}
                Almanac makes one when it starts if the last is over a day old.
              </p>
              <div className="mt-5 flex items-center gap-4">
                <Button tone="quiet" onClick={backUp} disabled={backup.busy}>
                  {backup.busy ? "Backing up…" : "Back up now"}
                </Button>
                <p role="status" className="text-muted">
                  {backup.text}
                </p>
              </div>
            </Card>

            <Card title="Data sources" aside="All free">
              <ul className="divide-y divide-line">
                {status.data.sources.map((source) => (
                  <li key={source.id} className="flex items-start justify-between gap-6 py-4">
                    <div>
                      <a
                        href={source.url}
                        target="_blank"
                        rel="noreferrer"
                        className="font-medium underline decoration-gold-soft underline-offset-4"
                      >
                        {source.name}
                      </a>
                      <p className="text-muted">
                        {source.data_types}. {source.limitations}
                      </p>
                      {source.last_success_at && (
                        <p className="text-sm text-muted">
                          Last download {dateTime(source.last_success_at)}
                        </p>
                      )}
                      {source.last_error && (
                        <p className="text-sm text-negative">Last problem: {source.last_error}</p>
                      )}
                    </div>
                    <Badge tone={source.status === "active" ? "good" : "neutral"}>
                      {source.status === "active"
                        ? "Connected"
                        : source.status === "disabled"
                          ? "Off"
                          : "Not connected"}
                    </Badge>
                  </li>
                ))}
              </ul>
            </Card>
            <p className="text-sm text-muted">
              Almanac {status.data.version} ·{" "}
              <Link to="/design" className="underline underline-offset-4">
                Design system
              </Link>
            </p>
          </>
        )}
      </div>
    </Page>
  );
}
