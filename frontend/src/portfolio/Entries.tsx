import { useState } from "react";
import { type PortfolioEntry, type PortfolioView, request } from "../api";
import { Dialog } from "../components/Dialog";
import { Grid } from "../components/Tables";
import { Button, Card } from "../components/ui";
import { calendarDate, dateTime } from "../format";
import { EntryDialog } from "./EntryDialog";
import { ENTRY, gain, money, shares } from "./words";

const STEP = 100;

export function Entries({ view, onChange }: { view: PortfolioView; onChange: (view: PortfolioView) => void }) {
  const [editing, setEditing] = useState<PortfolioEntry | null>(null);
  const [removing, setRemoving] = useState<{ path: string; text: string } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [count, setCount] = useState(STEP);
  const base = `portfolios/${view.portfolio.id}`;
  const link = "min-h-11 px-2 text-sm underline underline-offset-4";
  const what = (e: PortfolioEntry) => `${ENTRY[e.kind]}${e.ticker ? ` ${e.ticker}` : ""}, ${calendarDate(e.day)}`;

  async function remove() {
    try {
      onChange(await request<PortfolioView>(`${base}/${removing!.path}`, "DELETE"));
      setRemoving(null);
    } catch (error) {
      setProblem((error as Error).message);
    }
  }

  return (
    <div className="space-y-6">
      <Card title="Entries" aside={`${view.entries.length} in all`}>
        {view.entries.length === 0 ? (
          <p className="text-muted">Nothing entered yet.</p>
        ) : (
          <Grid
            label="Entries"
            corner="Entry"
            columns={["Shares", "Price", "Fees", "Change in cash", <span key="x" className="sr-only">Actions</span>]}
            rows={view.entries.slice(0, count).map((e) => ({
              head: (
                <>
                  <span className="block font-medium">{ENTRY[e.kind]} {e.ticker}</span>
                  <span className="block text-sm text-muted">{calendarDate(e.day)}</span>
                  {e.note && <span className="block max-w-60 text-sm text-muted">{e.note}</span>}
                </>
              ),
              cells: [
                e.quantity ? shares(e.quantity) : "–",
                e.price ? money(Number(e.price)) : "–",
                Number(e.fees) ? money(Number(e.fees)) : "–",
                e.kind === "split" ? "–" : gain(Number(e.amount)),
                <span key="actions">
                  <button type="button" className={link} aria-label={`Change ${what(e)}`} onClick={() => setEditing(e)}>Change</button>
                  <button
                    type="button"
                    className={link}
                    aria-label={`Delete ${what(e)}`}
                    onClick={() => {
                      setProblem(null);
                      setRemoving({ path: `entries/${e.id}`, text: `Delete this entry? ${what(e)}.` });
                    }}
                  >
                    Delete
                  </button>
                </span>,
              ],
            }))}
          />
        )}
        {view.entries.length > count && (
          <div className="mt-4"><Button tone="quiet" onClick={() => setCount(count + STEP)}>Show more</Button></div>
        )}
      </Card>
      {view.imports.length > 0 && (
        <Card title="Imported files">
          <ul className="divide-y divide-line">
            {view.imports.map((i) => (
              <li key={i.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span className="min-w-0 break-words">
                  {i.file_name} <span className="text-muted">{i.entries} entries, {dateTime(i.imported_at)}</span>
                </span>
                <button
                  type="button"
                  className={link}
                  onClick={() => {
                    setProblem(null);
                    setRemoving({ path: `imports/${i.id}`, text: `Remove the ${i.entries} entries that came from ${i.file_name}? Changes you made to them are lost too.` });
                  }}
                >
                  Undo import
                </button>
              </li>
            ))}
          </ul>
        </Card>
      )}
      {editing && (
        <EntryDialog portfolio={view.portfolio.id} tracksCash={view.portfolio.tracks_cash} entry={editing} onClose={() => setEditing(null)} onSaved={onChange} />
      )}
      {removing && (
        <Dialog title="Are you sure?" onClose={() => setRemoving(null)}>
          <p>{removing.text}</p>
          {problem && <p role="alert" className="text-negative">{problem}</p>}
          <div className="flex gap-3">
            <Button onClick={remove}>Delete</Button>
            <Button tone="quiet" onClick={() => setRemoving(null)}>Keep</Button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
