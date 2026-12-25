import { ArrowDownRight, ArrowRight, ArrowUpRight, type LucideIcon } from "lucide-react";
import { type ButtonHTMLAttributes, type ReactNode, useEffect, useRef } from "react";

export function Page(props: { title: string; intro?: ReactNode; children: ReactNode }) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = `${props.title} · Almanac`;
  }, [props.title]);
  useEffect(() => {
    // Tells screen-reader and keyboard users that a new page has opened.
    heading.current?.focus({ preventScroll: true });
    window.scrollTo?.(0, 0);
  }, []);
  return (
    <div className="page-enter mx-auto max-w-5xl">
      <h1 ref={heading} tabIndex={-1} className="text-4xl leading-tight sm:text-[44px]">
        {props.title}
      </h1>
      {props.intro && <div className="mt-2 max-w-2xl text-muted">{props.intro}</div>}
      <div className="mt-10">{props.children}</div>
    </div>
  );
}

export function Card(props: { title?: string; aside?: ReactNode; children: ReactNode }) {
  return (
    <section className="rounded-card border border-line bg-card p-6">
      {props.title && (
        <div className="mb-4 flex items-baseline justify-between gap-4">
          <h2 className="text-xl">{props.title}</h2>
          {props.aside && <div className="text-sm text-muted">{props.aside}</div>}
        </div>
      )}
      {props.children}
    </section>
  );
}

export function Button({
  tone = "primary",
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { tone?: "primary" | "quiet" }) {
  const look =
    tone === "primary"
      ? "bg-accent text-card hover:bg-accent-deep"
      : "border border-control text-ink hover:bg-ivory";
  return (
    <button
      type="button"
      {...props}
      className={`min-h-11 rounded-full px-5 text-sm font-medium transition-colors disabled:opacity-60 ${look}`}
    />
  );
}

/** Direction is shown by arrow, sign and words, never by colour alone. */
export function Change({ percent }: { percent: number }) {
  const rounded = Number(percent.toFixed(2));
  const [Icon, word, color, sign] =
    rounded > 0
      ? ([ArrowUpRight, "up", "text-positive", "+"] as const)
      : rounded < 0
        ? ([ArrowDownRight, "down", "text-negative", "−"] as const)
        : ([ArrowRight, "unchanged", "text-muted", ""] as const);
  return (
    <span className={`figures inline-flex items-center gap-1 font-medium ${color}`}>
      <Icon size={16} aria-hidden />
      <span className="sr-only">{word}</span>
      {sign}
      {Math.abs(rounded).toFixed(2)}%
    </span>
  );
}

export function Badge(props: { tone?: "neutral" | "good" | "warn"; children: ReactNode }) {
  const color = { neutral: "text-muted", good: "text-positive", warn: "text-gold" };
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-full bg-ivory px-3 py-0.5 text-[13px] font-medium ${color[props.tone ?? "neutral"]}`}
    >
      {props.children}
    </span>
  );
}

export function Loading({ label }: { label: string }) {
  return (
    <p role="status" className="py-2 text-muted">
      {label}
    </p>
  );
}

export function Problem(props: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="flex flex-wrap items-center gap-4 py-2">
      <p className="text-negative">{props.message}</p>
      <Button tone="quiet" onClick={props.onRetry}>
        Try again
      </Button>
    </div>
  );
}

export function EmptyState(props: { icon: LucideIcon; title: string; children: ReactNode }) {
  return (
    <section className="rounded-card border border-line bg-card px-6 py-14 sm:px-12">
      <props.icon size={26} strokeWidth={1.5} className="text-accent" aria-hidden />
      <h2 className="mt-5 text-2xl">{props.title}</h2>
      <div className="mt-2 max-w-xl text-muted">{props.children}</div>
    </section>
  );
}
