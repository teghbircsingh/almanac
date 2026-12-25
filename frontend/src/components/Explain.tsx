import { CircleHelp } from "lucide-react";
import { createContext, type ReactNode, useContext, useState } from "react";
import { type Entry, useApi } from "../api";
import { Dialog } from "./Dialog";

const Entries = createContext<Entry[]>([]);

/** Loads the help text once for everything inside it. */
export function ExplainProvider({ children }: { children: ReactNode }) {
  const entries = useApi<Entry[]>("explain");
  return <Entries.Provider value={entries.data ?? []}>{children}</Entries.Provider>;
}

export function EntryText({ entry, onOpen }: { entry: Entry; onOpen?: (id: string) => void }) {
  const entries = useContext(Entries);
  const related = entries.filter((e) => entry.related.includes(e.id));
  return (
    <>
      <p>{entry.what}</p>
      {entry.formula && (
        <p className="figures rounded-xl bg-ivory px-4 py-3 text-sm">{entry.formula}</p>
      )}
      <div>
        <h3 className="font-medium">Why it matters</h3>
        <p className="text-muted">{entry.why}</p>
      </div>
      <div>
        <h3 className="font-medium">Watch out</h3>
        <p className="text-muted">{entry.watch_out}</p>
      </div>
      {onOpen && related.length > 0 && (
        <p className="flex flex-wrap items-center gap-x-4 text-sm">
          <span className="text-muted">Related:</span>
          {related.map((e) => (
            <button
              key={e.id}
              type="button"
              className="min-h-11 underline underline-offset-4"
              onClick={() => onOpen(e.id)}
            >
              {e.title}
            </button>
          ))}
        </p>
      )}
    </>
  );
}

export const useEntry = (id: string) => useContext(Entries).find((e) => e.id === id);

/** A label with a question mark that opens plain-language help. */
export function Explain({ id, children }: { id: string; children: ReactNode }) {
  const entries = useContext(Entries);
  const [open, setOpen] = useState<string | null>(null);
  const entry = entries.find((e) => e.id === open);
  if (!entries.some((e) => e.id === id)) return children;
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(id)}
        className="inline-flex min-h-11 items-center gap-1.5 text-left hover:underline hover:underline-offset-4"
      >
        {children}
        <CircleHelp size={14} className="shrink-0 text-muted" aria-hidden />
        <span className="sr-only">: what is this?</span>
      </button>
      {entry && (
        <Dialog key={entry.id} title={entry.title} onClose={() => setOpen(null)}>
          <EntryText entry={entry} onOpen={setOpen} />
        </Dialog>
      )}
    </>
  );
}
