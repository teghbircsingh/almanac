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

const signed = (value: number, text: string) => (value < 0 ? `−${text}` : text);

/** 478834000000, "USD" gives $478.8 billion. Other currencies keep their code: TWD 2.9 trillion. */
export function bigMoney(value: number, currency: string | null): string {
  const size = Math.abs(value);
  const [divide, word] =
    size >= 999.95e9
      ? [1e12, " trillion"]
      : size >= 999.95e6
        ? [1e9, " billion"]
        : size >= 1e6
          ? [1e6, " million"]
          : [1, ""];
  const number = (size / divide).toLocaleString("en-US", {
    maximumFractionDigits: word ? 1 : 0,
  });
  return signed(value, `${currency === "USD" ? "$" : `${currency ?? ""} `}${number}${word}`);
}

export function price(value: number): string {
  return `$${value.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

/** Statement tables: millions for money and shares, plain for per-share figures. */
export function statementNumber(value: number, unit: "money" | "per_share" | "shares"): string {
  const shown = unit === "per_share" ? value : value / 1e6;
  const digits = unit === "per_share" ? 2 : shown !== 0 && Math.abs(shown) < 10 ? 1 : 0;
  const text = Math.abs(shown).toLocaleString("en-US", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
  return signed(Number(shown.toFixed(digits)), text);
}

export function metricValue(
  value: number,
  unit: "percent" | "times" | "money",
  currency: string | null,
): string {
  if (unit === "money") return bigMoney(value, currency);
  const text =
    unit === "percent" ? `${Math.abs(value * 100).toFixed(1)}%` : `${Math.abs(value).toFixed(1)}×`;
  return signed(Number((unit === "percent" ? value * 100 : value).toFixed(1)), text);
}

/** 0.055 gives 5.5%. */
export const percent = (value: number) => metricValue(value, "percent", null);

/** A share cannot be worth less than nothing, so a negative answer is said in words. */
export function worth(value: number, unit: "share" | "equity" | "business", currency: string | null): string {
  if (value < 0) return "Below zero";
  return unit === "share" ? price(value) : bigMoney(value, currency);
}

/** The day of a saved moment, in this Mac's time zone. */
export function dayOf(iso: string): string {
  return new Date(iso).toLocaleDateString("en-US", { dateStyle: "medium" });
}
