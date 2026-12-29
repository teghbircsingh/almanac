import { field } from "../components/data";

/** A box for longer text. */
export function Area(props: { name: string; label: string; hint?: string; value?: string; rows?: number; required?: boolean; max?: number }) {
  return (
    <label className="block font-medium">
      {props.label}
      {props.hint && <span className="block text-sm font-normal text-muted">{props.hint}</span>}
      <textarea name={props.name} className={`${field} py-3 font-normal`} rows={props.rows ?? 3} required={props.required} maxLength={props.max ?? 4000} defaultValue={props.value} />
    </label>
  );
}

/** Your own words, with the line breaks you typed. */
export const Words = ({ children }: { children: string }) => <p className="whitespace-pre-wrap wrap-anywhere">{children}</p>;

export const Out = ({ href, children }: { href: string; children: string }) => (
  <a href={href} target="_blank" rel="noreferrer" className="underline underline-offset-4">
    {children}
  </a>
);
