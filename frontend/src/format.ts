const NY = "America/New_York";

export function greeting(now: Date, name: string): string {
  const hour = now.getHours();
  const part = hour < 5 || hour >= 17 ? "evening" : hour < 12 ? "morning" : "afternoon";
  return name ? `Good ${part}, ${name}` : `Good ${part}`;
}

export function longDate(date: Date): string {
  return date.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" });
}

export function gigabytes(bytes: number): string {
  const gb = bytes / 1024 ** 3;
  return gb < 0.1 ? `${Math.round(bytes / 1024 ** 2)} MB` : `${gb.toFixed(1)} GB`;
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

/** A date with no time, such as a trading day. Never shifted by the time zone. */
export function calendarDate(day: string): string {
  return new Date(`${day}T00:00:00Z`).toLocaleDateString("en-US", {
    timeZone: "UTC",
    dateStyle: "medium",
  });
}

export function marketSentence(
  market: { is_open: boolean; changes_at: string; early_close: boolean; holiday: string | null },
  now: Date,
): string {
  const change = new Date(market.changes_at);
  const day = (d: Date) => d.toLocaleDateString("en-US", { timeZone: NY, dateStyle: "short" });
  const time = change.toLocaleTimeString("en-US", {
    timeZone: NY,
    hour: "numeric",
    minute: "2-digit",
  });
  const weekday = change.toLocaleDateString("en-US", { timeZone: NY, weekday: "long" });
  if (market.is_open) {
    return `Open until ${time} ET${market.early_close ? " (early close)" : ""}`;
  }
  const when = day(change) === day(now) ? "today" : weekday;
  const reason = market.holiday ? `Closed for ${market.holiday}` : "Closed";
  return `${reason} · opens ${when} at ${time} ET`;
}
