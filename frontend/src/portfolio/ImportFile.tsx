import { type ChangeEvent, useState } from "react";
import { type ImportPreview, type PortfolioView, request } from "../api";
import { field } from "../components/data";
import { Grid } from "../components/Tables";
import { Toggle } from "../components/Toggle";
import { Badge, Button, Card, Loading } from "../components/ui";
import { calendarDate } from "../format";
import { ENTRY, gain, shares } from "./words";

const COLUMNS: [string, string][] = [
  ["date", "Date"], ["kind", "Type of entry"], ["ticker", "Ticker"], ["quantity", "Shares"], ["price", "Price per share"],
  ["amount", "Amount"], ["fees", "Fees"], ["commission", "Commission"], ["description", "Description"],
];
const STATUS = { new: ["New", "good"], duplicate: ["Already here", "neutral"], skipped: ["Skipped", "warn"] } as const;
const SHOWN = 200;
type File = { file_name: string; text: string; columns: Record<string, string> | null };

export function ImportFile({ view, onDone }: { view: PortfolioView; onDone: (view: PortfolioView) => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [show, setShow] = useState<"all" | keyof typeof STATUS>("all");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const path = `portfolios/${view.portfolio.id}/imports`;

  async function look(next: File) {
    setFile(next);
    setBusy(true);
    setProblem(null);
    try {
      setPreview(await request<ImportPreview>(`${path}/preview`, "POST", next));
    } catch (error) {
      setPreview(null);
      setProblem((error as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function choose(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    if (chosen.size > 5_000_000) {
      setPreview(null);
      return setProblem("The file is larger than 5 MB. Export a shorter period.");
    }
    setShow("all");
    await look({ file_name: chosen.name, text: await chosen.text(), columns: null });
  }

  async function save() {
    setBusy(true);
    setProblem(null);
    try {
      onDone(await request<PortfolioView>(path, "POST", file));
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }

  const rows = preview?.rows.filter((r) => show === "all" || r.status === show) ?? [];
  return (
    <div className="space-y-6">
      <Card title="Import a broker file" aside="Stays on this Mac">
        <p className="max-w-2xl text-muted">
          On your broker's website, export your transaction history as CSV. Almanac shows what it understood before it saves
          anything. Importing the same file again adds nothing twice.
        </p>
        <label className="mt-4 block max-w-lg font-medium">
          CSV file
          <input type="file" accept=".csv,.tsv,.txt,text/csv" onChange={choose} className={`${field} py-2 font-normal`} />
        </label>
        {busy && <Loading label="Reading the file…" />}
        {problem && <p role="alert" className="mt-3 text-negative">{problem}</p>}
      </Card>
      {preview && file && (
        <Card title="Check before saving" aside={file.file_name}>
          <p className="figures">
            <b className="font-semibold">{preview.counts.new} new</b>, {preview.counts.duplicate} already here,{" "}
            {preview.counts.skipped} skipped.
          </p>
          {preview.new_tickers.length > 0 && (
            <p className="mt-2 text-muted">New here: {preview.new_tickers.join(", ")}. Check that these look right.</p>
          )}
          {preview.problem && <p role="alert" className="mt-3 text-negative">{preview.problem}</p>}
          <details className="mt-3" open={!!preview.problem && preview.rows.length === 0}>
            <summary className="min-h-11 cursor-pointer py-2.5 text-sm underline underline-offset-4">Which column is which</summary>
            <div className="grid gap-4 py-3 sm:grid-cols-3">
              {COLUMNS.map(([id, label]) => (
                <label key={id} className="block text-sm font-medium">
                  {label}
                  <select
                    className={field}
                    disabled={busy}
                    value={preview.columns[id] ?? ""}
                    onChange={(e) => {
                      const columns = { ...preview.columns };
                      if (e.target.value) columns[id] = e.target.value;
                      else delete columns[id];
                      void look({ ...file, columns });
                    }}
                  >
                    <option value="">Not in the file</option>
                    {preview.header.map((h) => <option key={h}>{h}</option>)}
                  </select>
                </label>
              ))}
            </div>
          </details>
          <Toggle
            label="Rows to show"
            value={show}
            options={[["all", "All"], ["new", "New"], ["duplicate", "Already here"], ["skipped", "Skipped"]]}
            onChange={setShow}
          />
          <Grid
            label="Rows in the file"
            corner="Row"
            columns={["Status", "Date", "Shares", "Change in cash"]}
            rows={rows.slice(0, SHOWN).map((r) => ({
              head: (
                <span className="block max-w-72 whitespace-normal">
                  <span className="block font-medium">{r.kind && r.status !== "skipped" ? `${ENTRY[r.kind]} ${r.ticker ?? ""}` : `Line ${r.line}`}</span>
                  {r.text && <span className="block text-sm text-muted">{r.text}</span>}
                  {r.reason && <span className="block text-sm">{r.reason}</span>}
                </span>
              ),
              cells: [
                <Badge key="s" tone={STATUS[r.status][1]}>{STATUS[r.status][0]}</Badge>,
                r.day ? calendarDate(r.day) : "–",
                r.quantity ? shares(r.quantity) : "–",
                r.amount && r.kind !== "split" ? gain(Number(r.amount)) : "–",
              ],
            }))}
          />
          {rows.length > SHOWN && <p className="mt-2 text-sm text-muted">Showing the first {SHOWN} of {rows.length} rows.</p>}
          <div className="mt-5">
            <Button disabled={busy || !!preview.problem || preview.counts.new === 0} onClick={save}>
              {preview.counts.new === 0 ? "Nothing new to save" : `Save ${preview.counts.new} ${preview.counts.new === 1 ? "entry" : "entries"}`}
            </Button>
          </div>
        </Card>
      )}
    </div>
  );
}
