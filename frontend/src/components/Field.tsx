import { type ReactNode, useId, useState } from "react";
import { Explain } from "./Explain";

const tidy = (value: number) => String(Number(value.toFixed(4)));

/**
 * A number the user can change. Percentages are typed as 5.5 and passed on as 0.055.
 * Nothing is sent while the text is not a usable number, and the reason is shown.
 */
export function NumberField(props: {
  label: string;
  help?: string;
  value: number | null;
  unit: "%" | string;
  min: number;
  max: number;
  changed?: boolean;
  slider?: boolean;
  hideLabel?: boolean;
  hint?: ReactNode;
  onChange: (value: number | null) => void;
}) {
  const id = useId();
  const [text, setText] = useState<string | null>(null);
  const scale = props.unit === "%" ? 100 : 1;
  const saved =
    props.value === null
      ? ""
      : props.unit === "%"
        ? String(Number((props.value * 100).toFixed(2)))
        : tidy(props.value);
  const shown = text ?? saved;
  const number = Number(shown.replaceAll(",", ""));
  const wrong = shown.trim() !== "" && !(number >= props.min && number <= props.max);

  function change(next: string) {
    setText(next);
    const parsed = Number(next.replaceAll(",", ""));
    if (next.trim() === "") props.onChange(null);
    else if (parsed >= props.min && parsed <= props.max) props.onChange(parsed / scale);
  }

  return (
    <div>
      {/* The help button sits beside the label, because a button inside a label is not allowed. */}
      <div className={props.hideLabel ? "sr-only" : "flex min-h-11 items-center gap-2"}>
        <label htmlFor={id}>{props.label}</label>
        {props.help && !props.hideLabel && (
          <Explain id={props.help}>
            <span className="sr-only">{props.label}</span>
          </Explain>
        )}
      </div>
      <div className="flex items-center gap-2">
        <input
          id={id}
          inputMode="decimal"
          value={shown}
          aria-invalid={wrong}
          aria-describedby={`${id}-note`}
          onChange={(event) => change(event.target.value)}
          onBlur={() => !wrong && setText(null)}
          className={`figures min-h-11 w-full min-w-20 max-w-44 rounded-xl border bg-card px-3 text-right ${
            wrong ? "border-negative" : "border-control"
          } ${props.changed ? "font-semibold" : ""}`}
        />
        <span className="text-sm text-muted">{props.unit}</span>
      </div>
      {props.slider && (
        <input
          type="range"
          aria-label={`${props.label}, slider`}
          min={props.min}
          max={props.max}
          step={0.5}
          value={Number.isFinite(number) ? number : props.min}
          onChange={(event) => change(event.target.value)}
          onPointerUp={() => setText(null)}
          className="mt-1 h-11 w-full max-w-64 accent-accent"
        />
      )}
      <p id={`${id}-note`} className={`text-sm ${wrong ? "text-negative" : "text-muted"}`}>
        {wrong
          ? `Enter a number from ${props.min.toLocaleString("en-US")} to ${props.max.toLocaleString("en-US")}. The results have not changed.`
          : (
              <>
                {props.changed && <b className="font-semibold text-ink">Yours. </b>}
                {props.hint}
              </>
            )}
      </p>
    </div>
  );
}
