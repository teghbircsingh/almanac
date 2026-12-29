import { Check, Circle } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router";
import { type Market, type Settings, type Status, useApi } from "../api";
import { Card, Loading, Page, Problem } from "../components/ui";
import { HomePortfolio } from "../portfolio/HomeCard";
import { dateTime, gigabytes, greeting, longDate, marketSentence } from "../format";

function Step(props: { done: boolean; title: string; detail: string }) {
  const Icon = props.done ? Check : Circle;
  return (
    <li className="flex gap-4 py-4">
      <Icon
        size={18}
        className={`mt-1 shrink-0 ${props.done ? "text-positive" : "text-control"}`}
        aria-hidden
      />
      <div className="flex-1">
        <span className="font-medium">{props.title}</span>
        <span className="sr-only">{props.done ? " (done)" : " (not done)"}</span>
        <p className="text-muted">{props.detail}</p>
      </div>
    </li>
  );
}

export function Home() {
  const market = useApi<Market>("market", 60_000);
  const settings = useApi<Settings>("settings");
  const status = useApi<Status>("status");
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 60_000);
    return () => clearInterval(timer);
  }, []);

  return (
    <Page
      title={greeting(now, settings.data?.display_name ?? "")}
      intro={
        <>
          <p>{longDate(now)}</p>
          <p className="mt-3 flex items-center gap-2 text-ink">
            {market.data ? (
              <>
                <span
                  className={`size-2 shrink-0 rounded-full ${market.data.is_open ? "bg-positive" : "bg-control"}`}
                  aria-hidden
                />
                <span>US market: {marketSentence(market.data, now)}</span>
              </>
            ) : (
              <span className="text-muted">{market.error ?? "Checking market hours…"}</span>
            )}
          </p>
        </>
      }
    >
      <div className="mb-6">
        <HomePortfolio />
      </div>
      <div className="grid items-start gap-6 lg:grid-cols-[1.6fr_1fr]">
        <Card title="Set up your research desk">
          {settings.error && !settings.data ? (
            <Problem message={settings.error} onRetry={settings.reload} />
          ) : !settings.data ? (
            <Loading label="Loading your setup…" />
          ) : (
            <>
              <ul className="divide-y divide-line">
                <Step
                  done={!!settings.data.display_name}
                  title="Add your name"
                  detail="Used only for the greeting above."
                />
                <Step
                  done={!!settings.data.sec_contact_email}
                  title="Add a contact email for the SEC"
                  detail="The SEC asks for one before it shares filings. It goes nowhere else."
                />
                <Step
                  done={
                    !!status.data?.sources.some(
                      (s) => s.id === "sec-edgar" && s.status === "active",
                    )
                  }
                  title="Download your first company"
                  detail="Search for one under Companies, then read what it reported."
                />
              </ul>
              <Link
                to="/settings"
                className="mt-4 inline-flex min-h-11 items-center rounded-full bg-accent px-5 text-sm font-medium text-card transition-colors hover:bg-accent-deep"
              >
                Open settings
              </Link>
            </>
          )}
        </Card>
        <Card title="On this Mac">
          {status.error && !status.data ? (
            <Problem message={status.error} onRetry={status.reload} />
          ) : !status.data ? (
            <Loading label="Checking storage…" />
          ) : (
            <dl className="space-y-4">
              <div>
                <dt className="text-sm text-muted">Almanac is using</dt>
                <dd className="figures font-serif text-3xl">
                  {gigabytes(status.data.storage.app_bytes)}
                </dd>
                <dd className="text-sm text-muted">
                  of its {gigabytes(status.data.storage.app_limit_bytes)} limit.{" "}
                  {gigabytes(status.data.storage.free_bytes)} free on your Mac.
                </dd>
              </div>
              {!status.data.storage.downloads_allowed && (
                <div className="text-negative">{status.data.storage.message}</div>
              )}
              <div>
                <dt className="text-sm text-muted">Last backup</dt>
                <dd>
                  {status.data.last_backup_at ? dateTime(status.data.last_backup_at) : "None yet"}
                </dd>
              </div>
            </dl>
          )}
        </Card>
      </div>
    </Page>
  );
}
