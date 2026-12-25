import { Badge, Button, Card, Change, Loading, Page, Problem } from "../components/ui";

const colors = [
  ["Cream", "bg-cream", "Page"],
  ["Ivory", "bg-ivory", "Navigation, badges"],
  ["Card", "bg-card", "Surfaces"],
  ["Ink", "bg-ink", "Main text"],
  ["Muted", "bg-muted", "Supporting text"],
  ["Forest", "bg-accent", "Actions"],
  ["Positive", "bg-positive", "Gains"],
  ["Negative", "bg-negative", "Losses, errors"],
  ["Gold", "bg-gold", "Caution text"],
  ["Soft gold", "bg-gold-soft", "Decoration only"],
];

export function Design() {
  return (
    <Page title="Design system" intro="The building blocks of every Almanac page.">
      <div className="space-y-6">
        <Card title="Color">
          <ul className="grid grid-cols-2 gap-5 sm:grid-cols-5">
            {colors.map(([name, swatch, use]) => (
              <li key={name}>
                <div className={`h-16 rounded-xl border border-line ${swatch}`} />
                <p className="mt-2 font-medium">{name}</p>
                <p className="text-sm text-muted">{use}</p>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Type">
          <p className="font-serif text-4xl">Newsreader, for headings</p>
          <p className="mt-3">Inter, for reading and controls.</p>
          <p className="figures mt-3">
            1,234.50
            <br />
            9,876.10
          </p>
          <p className="text-sm text-muted">Figures line up in columns.</p>
        </Card>
        <Card title="Direction" aside="Demo figures, not market data">
          <div className="flex flex-wrap gap-8">
            <Change percent={1.24} />
            <Change percent={-0.87} />
            <Change percent={0} />
          </div>
        </Card>
        <Card title="Controls and labels">
          <div className="flex flex-wrap items-center gap-4">
            <Button>Primary</Button>
            <Button tone="quiet">Quiet</Button>
            <Button disabled>Unavailable</Button>
            <Badge tone="good">Connected</Badge>
            <Badge tone="warn">Delayed</Badge>
            <Badge>Not connected</Badge>
          </div>
        </Card>
        <Card title="Waiting and errors">
          <Loading label="Loading filings…" />
          <Problem message="This is an example error." onRetry={() => {}} />
        </Card>
      </div>
    </Page>
  );
}
