/** One choice from a few, as a row of buttons. The choice is shown by weight and fill. */
export function Toggle<T extends string>(props: {
  label: string;
  options: readonly (readonly [T, string])[];
  value: T;
  onChange: (value: T) => void;
}) {
  return (
    <fieldset className="flex flex-wrap gap-1">
      <legend className="sr-only">{props.label}</legend>
      {props.options.map(([value, text]) => (
        <button
          key={value}
          type="button"
          aria-pressed={props.value === value}
          onClick={() => props.onChange(value)}
          className={`min-h-11 rounded-full px-4 text-sm transition-colors ${
            props.value === value ? "bg-ivory font-semibold text-ink" : "text-muted hover:text-ink"
          }`}
        >
          {text}
        </button>
      ))}
    </fieldset>
  );
}
