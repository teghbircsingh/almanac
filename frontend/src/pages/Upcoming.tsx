import { BookOpen, Calculator, ChartPie, Compass, Landmark, type LucideIcon, SlidersHorizontal } from "lucide-react";
import { EmptyState, Page } from "../components/ui";

type Section = {
  title: string;
  intro: string;
  icon: LucideIcon;
  milestone: number;
  headline: string;
  plans: [string, string][];
};

/** Pages that are designed but not built. They say so plainly and show no figures. */
export const upcoming: Record<string, Section> = {
  discover: {
    title: "Discover",
    intro: "Companies where something changed, and why it may or may not matter.",
    icon: Compass,
    milestone: 5,
    headline: "No discoveries yet",
    plans: [
      ["What changed", "The specific development, with a link to the filing."],
      ["Second source", "Whether anything independent backs it up."],
      ["The case against", "Why it may already be reflected in the price."],
      ["Watchlist", "Companies you're following."],
    ],
  },
  portfolio: {
    title: "Portfolio",
    intro: "What you own, how it's doing, and where your risks overlap.",
    icon: ChartPie,
    milestone: 4,
    headline: "No holdings yet",
    plans: [
      ["Your holdings", "Entered by hand or imported from a brokerage file."],
      ["True performance", "Returns kept separate from money you add or withdraw."],
      ["Hidden overlap", "The same companies held through different funds."],
      ["Stress tests", "Rough effects of a market fall or a rate rise."],
    ],
  },
  markets: {
    title: "Markets",
    intro: "Rates, inflation and growth, explained in plain English.",
    icon: Landmark,
    milestone: 7,
    headline: "No market data yet",
    plans: [
      ["What moved", "Each release, and how it was later revised."],
      ["Why it matters", "Which industries and holdings it touches."],
      ["Calendar", "Earnings, economic releases and Fed meetings."],
    ],
  },
  options: {
    title: "Options",
    intro: "Start with what you believe, then see everything that could go wrong.",
    icon: SlidersHorizontal,
    milestone: 6,
    headline: "Options research isn't built yet",
    plans: [
      ["Your view", "Direction, timing and reason come before any contract."],
      ["Most you could lose", "Shown as prominently as the potential gain."],
      ["Three-way comparison", "The option, the shares, and doing nothing."],
      ["Time and volatility", "How you can be right and still lose money."],
    ],
  },
  research: {
    title: "Research",
    intro: "Memos, your theses, and an honest record of how they turned out.",
    icon: BookOpen,
    milestone: 8,
    headline: "No research yet",
    plans: [
      ["Memos", "The case for, the case against, and what would settle it."],
      ["Journal", "Your reasoning, saved so it can't be rewritten later."],
      ["Track record", "Predictions against simple baselines, with sample size."],
    ],
  },
  tools: {
    title: "Tools",
    intro: "Calculators for testing assumptions, not predicting the future.",
    icon: Calculator,
    milestone: 3,
    headline: "The first calculators arrive with company valuations",
    plans: [
      ["Discounted cash flow", "What a business may be worth under your assumptions."],
      ["Reverse DCF", "What today's price already assumes."],
      ["Compounding", "How time, contributions and returns interact."],
    ],
  },
};

export function Upcoming({ section }: { section: Section }) {
  return (
    <Page title={section.title} intro={section.intro}>
      <EmptyState icon={section.icon} title={section.headline}>
        Planned for milestone {section.milestone}. Nothing on this page is live.
      </EmptyState>
      <h2 className="mb-2 mt-12 text-xl">What this page will show</h2>
      <dl className="divide-y divide-line border-y border-line">
        {section.plans.map(([term, detail]) => (
          <div key={term} className="grid gap-1 py-4 sm:grid-cols-[220px_1fr]">
            <dt className="font-medium">{term}</dt>
            <dd className="text-muted">{detail}</dd>
          </div>
        ))}
      </dl>
    </Page>
  );
}
