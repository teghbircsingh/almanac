# Almanac

Private, local equity research app for one user (a finance student, new to coding). Explain things in plain language; be direct about limits and disagree when warranted.

Read `PROJECT_STATUS.md` first, then only the doc you need in `docs/`.

## Never
- Add code that places orders, moves money, or changes a brokerage account. `test_no_order_execution_code` guards this.
- Show invented financial data. Missing means "unavailable". Demo figures must be labelled.
- Spend money: no paid APIs, no pay-as-you-go credits, no cloud hosting.
- Send portfolio data to any outside service, AI included, without the user's explicit permission.
- Ask for passwords or keys in chat. Never log or commit them.
- Edit an applied migration. Add the next numbered file. (`0001` may change only until real data exists.)
- Store or cache FRED data; its terms forbid it.

## Always
- Code calculates, AI explains. Every AI number must match a stored fact.
- Keep every reported version of a fact with its filing date.
- Call `storage.require_space()` before any download. App limit 4.5 GB; pause below 5 GB free.
- Check financial math against an independent reference in a test.
- Show source, date and freshness beside every figure. Never signal by color alone.
- At the end of a milestone, update the status, tasks, test results and changelog docs.

## Commands
- Run: `./start.command` · Backup: `./start.command backup` · Restore: `./start.command restore FILE`
- Backend tests: `cd backend && uv run pytest -q` · Lint: `uv run ruff check . && uv run ruff format --check .`
- Frontend: `cd frontend && npm test` · `npm run typecheck` · `npm run build`
- Preview with a throwaway database: `ALMANAC_PORT=8770 ALMANAC_DATA_DIR=/tmp/almanac-preview ./start.command serve --no-browser`

## Ways of working
- One milestone per session. Targeted edits; avoid rereading the whole codebase.
- No helper agents, parallel runs or fast mode unless the user asks.
- Suggest a model or effort change when it would materially help (table in `docs/TASKS.md`).
