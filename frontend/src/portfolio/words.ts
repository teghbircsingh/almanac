import type { EntryKind, PortfolioKind } from "../api";
import { price } from "../format";

export const KINDS: Record<PortfolioKind, [string, string]> = {
  actual: ["Real money", "What you really own."],
  hypothetical: ["Hypothetical", "A what-if. Never mixed with real money."],
  research: ["Research", "Ideas you are following, with made-up amounts."],
};
export const ENTRY: Record<EntryKind, string> = {
  buy: "Buy",
  sell: "Sell",
  deposit: "Deposit",
  withdrawal: "Withdrawal",
  dividend: "Dividend",
  interest: "Interest",
  fee: "Fee",
  split: "Split",
};

/** −$1,234.50, with a real minus sign before the dollar. */
export const money = (value: number) => (Math.round(value * 100) < 0 ? `−${price(-value)}` : price(Math.abs(value)));
export const gain = (value: number) => (Math.round(value * 100) > 0 ? `+${money(value)}` : money(value));
export const shares = (value: number | string) => Number(value).toLocaleString("en-US", { maximumFractionDigits: 4 });
