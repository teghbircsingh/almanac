type Bar = { id: string; label: string; kind: "total" | "change"; amount: number; after: number; text: string };

const LOOK = {
  total: "bg-accent",
  minus: "bg-gold-soft",
  plus: "border-2 border-accent bg-card",
};
export const lookOf = (b: Pick<Bar, "kind" | "amount">) =>
  b.kind === "total" ? "total" : b.amount < 0 ? "minus" : "plus";

/**
 * Steps from one total to the next, one row each. Every bar starts where the last one ended.
 * Rows rather than columns, so long names stay readable on a phone.
 */
export function Waterfall(props: { label: string; bars: Bar[]; onOpen: (id: string) => void }) {
  const ends = props.bars.flatMap((b) => [b.after, b.kind === "total" ? 0 : b.after - b.amount]);
  const low = Math.min(0, ...ends);
  const size = Math.max(0, ...ends) - low || 1;
  const at = (v: number) => ((v - low) / size) * 100;
  const present = new Set(props.bars.map(lookOf));
  return (
    <div>
      <ul className="mb-3 flex flex-wrap gap-x-6 gap-y-1 text-sm text-muted">
        {(
          [
            ["total", "What is left at this point"],
            ["minus", "Takes away"],
            ["plus", "Adds"],
          ] as const
        ).map(
          ([look, text]) =>
            present.has(look) && (
              <li key={look} className="flex items-center gap-2">
                <span aria-hidden className={`h-3 w-5 rounded-[3px] ${LOOK[look]}`} />
                {text}
              </li>
            ),
        )}
      </ul>
      <ol aria-label={props.label}>
        {props.bars.map((b) => {
          const from = b.kind === "total" ? 0 : b.after - b.amount;
          const left = Math.min(from, b.after);
          return (
            <li key={b.id}>
              <button
                type="button"
                onClick={() => props.onOpen(b.id)}
                className="grid min-h-11 w-full grid-cols-[1fr_auto] items-center gap-x-4 rounded-lg px-2 py-1.5 text-left hover:bg-ivory sm:grid-cols-[14rem_1fr_7rem]"
              >
                <span className={b.kind === "total" ? "font-semibold" : ""}>{b.label}</span>
                <span className={`figures text-right sm:order-3 ${b.kind === "total" ? "font-semibold" : ""}`}>
                  {b.text}
                </span>
                <span aria-hidden className="relative col-span-2 h-5 sm:order-2 sm:col-span-1">
                  <span className="absolute inset-y-0 w-px bg-control" style={{ left: `${at(0)}%` }} />
                  <span
                    className={`absolute inset-y-0 min-w-[2px] rounded-[4px] ${LOOK[lookOf(b)]}`}
                    style={{ left: `${at(left)}%`, width: `${(Math.abs(b.after - from) / size) * 100}%` }}
                  />
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
