import { type FormEvent, useState } from "react";
import { type EntryKind, type PortfolioEntry, type PortfolioView, request } from "../api";
import { field } from "../components/data";
import { Dialog } from "../components/Dialog";
import { Button } from "../components/ui";
import { ENTRY } from "./words";

const HINTS: Partial<Record<EntryKind, string>> = {
  buy: "Use the shares and price from the day itself, even if the company split its shares later.",
  dividend: "The cash you received. If it bought more shares, add that as a purchase too.",
  split: "Only needed when Almanac has no prices for this ticker. Otherwise it adjusts your shares itself.",
  deposit: "Money you moved into this account.",
  withdrawal: "Money you moved out of this account.",
};
const plain = (text: FormDataEntryValue | null) => String(text ?? "").replace(/[$,\s]/g, "") || null;

export function EntryDialog(props: {
  portfolio: number;
  tracksCash: boolean;
  entry?: PortfolioEntry;
  onClose: () => void;
  onSaved: (view: PortfolioView) => void;
}) {
  const { entry } = props;
  const [kind, setKind] = useState<EntryKind>(entry?.kind ?? "buy");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const trade = kind === "buy" || kind === "sell";
  const kinds = (Object.keys(ENTRY) as EntryKind[]).filter(
    (k) => props.tracksCash || k === entry?.kind || (k !== "deposit" && k !== "withdrawal"),
  );
  const now = new Date();
  const today = new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setProblem(null);
    try {
      props.onSaved(
        await request<PortfolioView>(
          `portfolios/${props.portfolio}/entries${entry ? `/${entry.id}` : ""}`,
          entry ? "PUT" : "POST",
          {
            kind,
            day: form.get("day"),
            ticker: String(form.get("ticker") ?? "").trim() || null,
            quantity: plain(form.get("quantity")),
            price: plain(form.get("price")),
            amount: plain(form.get("amount")),
            fees: plain(form.get("fees")) ?? "0",
            note: form.get("note") || null,
          },
        ),
      );
      props.onClose();
    } catch (error) {
      setProblem((error as Error).message);
      setBusy(false);
    }
  }

  const input = (name: string, label: string, value: string | null | undefined, required = true) => (
    <label className="block min-w-0 font-medium">
      {label}
      <input name={name} className={`${field} figures`} inputMode="decimal" autoComplete="off" required={required} defaultValue={value ?? ""} />
    </label>
  );

  return (
    <Dialog title={entry ? "Change entry" : "Add an entry"} onClose={props.onClose}>
      <form onSubmit={submit} className="space-y-4">
        <p className="text-muted">This records something you did elsewhere. Almanac cannot trade or move money.</p>
        <div className="grid gap-4 sm:grid-cols-2">
          <label className="block font-medium">
            Type
            <select className={field} value={kind} onChange={(e) => setKind(e.target.value as EntryKind)}>
              {kinds.map((k) => (
                <option key={k} value={k}>{ENTRY[k]}</option>
              ))}
            </select>
          </label>
          <label className="block font-medium">
            Date
            <input name="day" type="date" className={field} required max={today} defaultValue={entry?.day ?? today} />
          </label>
          {(trade || kind === "dividend" || kind === "split") && (
            <label className="block font-medium">
              Ticker
              <input name="ticker" className={field} required maxLength={12} autoCapitalize="characters" autoComplete="off" spellCheck={false} defaultValue={entry?.ticker ?? ""} />
            </label>
          )}
          {trade && input("quantity", "Shares", entry?.quantity)}
          {kind === "split" && input("quantity", "Extra shares received", entry?.quantity)}
          {trade && input("price", "Price per share", entry?.price)}
          {trade && input("fees", "Fees", entry?.fees === "0" ? "" : entry?.fees, false)}
          {!trade && kind !== "split" && input("amount", "Amount", entry?.amount.replace("-", ""))}
        </div>
        <label className="block font-medium">
          Note
          <input name="note" className={field} maxLength={300} autoComplete="off" defaultValue={entry?.note ?? ""} />
        </label>
        {HINTS[kind] && <p className="text-sm text-muted">{HINTS[kind]}</p>}
        {problem && <p role="alert" className="text-negative">{problem}</p>}
        <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save entry"}</Button>
      </form>
    </Dialog>
  );
}
