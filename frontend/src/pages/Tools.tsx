import { useEffect, useRef, useState } from "react";
import { type DcfResult, request } from "../api";
import { Explain, ExplainProvider } from "../components/Explain";
import { NumberField } from "../components/Field";
import { Grid, SensitivityTable } from "../components/Tables";
import { Button, Card, Loading, Page, Problem } from "../components/ui";
import { bigMoney, percent, worth } from "../format";

type Inputs = Record<string, number | null>;

/** Round, made-up numbers so the page is not empty. Always labelled as an example. */
const EXAMPLE: Inputs = {
  revenue: 1000e6, growth: 0.08, start_margin: 0.15, margin: 0.18, tax_rate: 0.21, reinvestment: 0.04, final_reinvestment: 0.03,
  discount_rate: 0.1, terminal_growth: 0.025, debt: 300e6, cash: 100e6, shares: 100e6, price: 20,
};
const RATES: [string, string, string, number, number, string][] = [
  ["growth", "Sales growth a year, years 1 to 5", "revenue_growth", -50, 100, "Faster growth lifts value only if the business earns more than it reinvests."],
  ["margin", "Operating margin from year 5", "operating_margin", -100, 100, "The part of sales left after running costs."],
  ["start_margin", "Operating margin today", "operating_margin", -100, 100, "The margin moves from here in equal steps over five years."],
  ["discount_rate", "Discount rate", "discount_rate", 3, 40, "The yearly return you ask for. Higher means worth less today."],
  ["terminal_growth", "Growth after year 10", "terminal_growth", -5, 10, "Must stay below the discount rate."],
  ["reinvestment", "Reinvestment, share of sales", "reinvestment", -100, 100, "Cash put back in to grow, so owners do not get it."],
  ["final_reinvestment", "Reinvestment from year 10", "final_reinvestment", -100, 100, "Slower growth needs less, so this is usually lower."],
  ["tax_rate", "Tax rate", "tax_rate", 0, 60, "Taken from operating profit. Losses earn no refund here."],
];
const AMOUNTS: [string, string, string, number, number][] = [
  ["revenue", "Revenue, last 12 months", "revenue", 0.001, 1e8],
  ["debt", "Total debt", "total_debt", 0, 1e8],
  ["cash", "Cash and investments", "cash", 0, 1e8],
];

function Calculator() {
  const [inputs, setInputs] = useState<Inputs>(EXAMPLE);
  const [resets, setResets] = useState(0);
  const [result, setResult] = useState<DcfResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [again, setAgain] = useState(0);
  const latest = useRef(0);
  const empty = Object.entries(inputs).some(([key, value]) => value === null && key !== "price");
  const example = JSON.stringify(inputs) === JSON.stringify(EXAMPLE);

  useEffect(() => {
    const mine = ++latest.current;
    if (empty) return;
    const timer = setTimeout(() => {
      request<DcfResult>("tools/dcf", "POST", inputs)
        .then((answer) => {
          if (mine !== latest.current) return;
          setResult(answer);
          setError(null);
        })
        .catch((problem: Error) => mine === latest.current && setError(problem.message));
    }, 250);
    return () => clearTimeout(timer);
  }, [inputs, empty, again]);

  const set = (key: string, value: number | null) => setInputs((old) => ({ ...old, [key]: value }));
  const old = empty || error !== null;

  return (
    <div className="space-y-6" key={resets}>
      <Card
        title="Your numbers"
        aside={
          example ? (
            "Example, not a real company"
          ) : (
            <Button
              tone="quiet"
              onClick={() => {
                setInputs(EXAMPLE);
                setResets(resets + 1);
              }}
            >
              Back to the example
            </Button>
          )
        }
      >
        <div className="grid gap-6 sm:grid-cols-2">
          {AMOUNTS.map(([key, label, help, min, max]) => (
            <NumberField
              key={key} label={label} help={help} unit="$ million" min={min} max={max}
              value={inputs[key] === null ? null : inputs[key]! / 1e6}
              onChange={(x) => set(key, x === null ? null : x * 1e6)}
            />
          ))}
          <NumberField
            label="Diluted shares" help="shares_diluted" unit="million" min={0.001} max={1e7}
            value={inputs.shares === null ? null : inputs.shares / 1e6}
            onChange={(x) => set("shares", x === null ? null : x * 1e6)}
          />
          {RATES.map(([key, label, help, min, max, hint]) => (
            <NumberField
              key={key} slider label={label} help={help} unit="%" min={min} max={max} hint={hint}
              value={inputs[key]} onChange={(x) => set(key, x)}
            />
          ))}
        </div>
      </Card>
      {error && !result && <Problem message={error} onRetry={() => setAgain(again + 1)} />}
      {!error && !result && <Loading label="Calculating…" />}
      {old && result && (
        <p role="alert" className="text-negative">
          {error ?? "Fill in every box."} The results below are from before your last change.
        </p>
      )}
      {result && (
        <>
          <Card title="Discounted cash flow" aside={example ? "Example" : "Your estimate"}>
            <p>
              Under these assumptions, one share is worth about{" "}
              <b className="figures">{worth(result.share, "share", "USD")}</b>. The whole business is
              worth {worth(result.business, "business", "USD")}, and the owners' part after debt and
              cash is {worth(result.equity, "equity", "USD")}.
            </p>
            {result.terminal_share !== null && (
              <p className="mt-2 text-muted">
                {result.terminal_share > 1
                  ? "All of the value comes from after year 10, because the first ten years together use up cash."
                  : `${percent(result.terminal_share)} of the value comes from after year 10, the part nobody can check.`}
              </p>
            )}
            <div className="flex flex-wrap gap-x-6">
              <Explain id="dcf">How this works</Explain>
              <Explain id="terminal_value">Value after year 10</Explain>
            </div>
            <div className="mt-4">
              <h3 className="mb-1 font-medium">If growth or the discount rate were different</h3>
              <SensitivityTable data={result.sensitivity} corner="Sales growth" unit="share" currency="USD" />
            </div>
            <details className="mt-3">
              <summary className="min-h-11 cursor-pointer py-2.5 underline underline-offset-4">Show each year</summary>
              <Grid
                label="Year by year" corner="Year" columns={result.years.map((y) => y.year)}
                rows={[
                  { head: "Revenue", cells: result.years.map((y) => bigMoney(y.revenue, "USD")) },
                  { head: "Operating income", cells: result.years.map((y) => bigMoney(y.operating_income, "USD")) },
                  { head: "Free cash flow", cells: result.years.map((y) => bigMoney(y.cash_flow, "USD")) },
                  { head: "Worth today", cells: result.years.map((y) => bigMoney(y.present_value, "USD")) },
                ]}
              />
            </details>
          </Card>
          <Card title="Reverse DCF" aside={example ? "Example" : "Your estimate"}>
            <NumberField
              label="Share price" unit="$" min={0.0001} max={1e7} value={inputs.price}
              onChange={(x) => set("price", x)}
            />
            <p className="mt-3">
              {inputs.price === null ? (
                "Enter a share price to see the growth it needs."
              ) : result.implied_growth === null ? (
                "No growth between −50% and 100% a year gives that price with your other assumptions."
              ) : (
                <>
                  That price needs sales to grow about <b className="figures">{percent(result.implied_growth)} a year</b>{" "}
                  for five years, with your other assumptions unchanged.
                </>
              )}
            </p>
            <Explain id="reverse_dcf">How this works</Explain>
          </Card>
        </>
      )}
      <p className="text-muted">
        Results are what-if answers, not predictions. For a real company, open it under Companies and use
        its Valuation tab. More calculators, such as compounding, are planned.
      </p>
    </div>
  );
}

export function Tools() {
  return (
    <Page title="Tools" intro="Calculators for testing assumptions, not predicting the future.">
      <ExplainProvider>
        <Calculator />
      </ExplainProvider>
    </Page>
  );
}
