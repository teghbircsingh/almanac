import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router";
import { type Company, type Listing, request, type SearchResult, useApi } from "../api";
import { field } from "../components/data";
import { Button, Card, Loading, Page, Problem } from "../components/ui";
import { calendarDate } from "../format";

function Results({ query, onBusy }: { query: string; onBusy: (busy: boolean) => void }) {
  const { data, error, reload } = useApi<SearchResult>(`search?q=${encodeURIComponent(query)}`);
  const [working, setWorking] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const navigate = useNavigate();

  async function run(name: string, action: () => Promise<void>) {
    setWorking(name);
    setProblem(null);
    onBusy(true);
    try {
      await action();
    } catch (failure) {
      setProblem((failure as Error).message);
    } finally {
      setWorking(null);
      onBusy(false);
    }
  }
  const download = (listing: Listing) =>
    run(listing.ticker, async () => {
      const loaded = await request<Company>("companies", "POST", { ticker: listing.ticker });
      navigate(`/companies/${loaded.id}`);
    });

  if (error && !data) return <Problem message={error} onRetry={reload} />;
  if (!data) return <Loading label="Searching…" />;
  return (
    <>
      {problem && <p role="alert" className="py-2 text-negative">{problem}</p>}
      {working && (
        <p role="status" className="py-2 text-muted">
          {working === "list"
            ? "Downloading the SEC's company list…"
            : `Downloading ${working} from the SEC and Alpaca. This can take up to a minute…`}
        </p>
      )}
      {data.listed === 0 ? (
        <div className="space-y-4">
          <p>
            Almanac needs the SEC's list of companies before it can search. It is a small download
            and stays on this Mac.
          </p>
          {data.has_email ? (
            <Button
              disabled={!!working}
              onClick={() =>
                run("list", async () => {
                  await request("listings", "POST");
                  await reload();
                })
              }
            >
              Download the company list
            </Button>
          ) : (
            <p>
              First,{" "}
              <Link to="/settings" className="underline underline-offset-4">
                add a contact email in Settings
              </Link>
              . The SEC requires one, and it is sent only to sec.gov.
            </p>
          )}
        </div>
      ) : (
        query && (
          <>
            {data.results.length === 0 && (
              <p className="text-muted">
                Nothing matches “{query}”. The list covers companies that file with the SEC, so some
                funds and foreign companies are missing.
              </p>
            )}
            <ul className="divide-y divide-line">
              {data.results.map((r) => (
                <li key={r.cik} className="flex items-center justify-between gap-4 py-2">
                  <div className="min-w-0">
                    <p className="truncate font-medium">{r.name}</p>
                    <p className="text-sm text-muted">
                      {r.ticker}
                      {r.exchange && ` · ${r.exchange}`}
                    </p>
                  </div>
                  {r.company_id ? (
                    <Link
                      to={`/companies/${r.company_id}`}
                      aria-label={`Open ${r.name}`}
                      className="inline-flex min-h-11 items-center px-3 text-sm font-medium underline underline-offset-4"
                    >
                      Open
                    </Link>
                  ) : (
                    <Button
                      tone="quiet"
                      disabled={!!working}
                      aria-label={`Download ${r.name}`}
                      onClick={() => download(r)}
                    >
                      Download
                    </Button>
                  )}
                </li>
              ))}
            </ul>
          </>
        )
      )}
    </>
  );
}

export function Companies() {
  const companies = useApi<Company[]>("companies");
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), 200); // wait for a pause in typing
    return () => clearTimeout(timer);
  }, [text]);

  return (
    <Page title="Companies" intro="Find a company, then read what it reported and how its price has moved.">
      <div className="space-y-6">
        <Card title="Search">
          <label className="mb-4 block max-w-lg font-medium">
            Ticker or company name
            <input
              type="search"
              className={field}
              value={text}
              maxLength={80}
              disabled={busy}
              autoComplete="off"
              spellCheck={false}
              onChange={(e) => setText(e.target.value)}
            />
          </label>
          <Results query={query} onBusy={setBusy} />
        </Card>
        <Card title="On this Mac" aside="Already downloaded">
          {companies.error && !companies.data && (
            <Problem message={companies.error} onRetry={companies.reload} />
          )}
          {!companies.error && !companies.data && <Loading label="Loading companies…" />}
          {companies.data?.length === 0 && (
            <p className="text-muted">Nothing yet. Search above to download your first company.</p>
          )}
          <ul className="divide-y divide-line">
            {companies.data?.map((c) => (
              <li key={c.id}>
                <Link
                  to={`/companies/${c.id}`}
                  className="flex min-h-14 flex-wrap items-center justify-between gap-x-4 py-2 hover:underline hover:underline-offset-4"
                >
                  <span className="font-medium">
                    {c.name} <span className="text-muted">{c.ticker}</span>
                  </span>
                  <span className="text-sm text-muted">
                    {c.last_price_on
                      ? `Prices to ${calendarDate(c.last_price_on)}`
                      : "Prices unavailable"}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </Page>
  );
}
