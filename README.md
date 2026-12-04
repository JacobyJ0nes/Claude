# Congress Trading Mirror (Paper Trading)

Every weekday at market open, this pulls the trailing 12 months of
congressional stock trading disclosures, simulates each active member's
return, equal-weight mirrors the top performers' currently open positions
into an Alpaca **paper** trading account, and emails a summary.

## Setup

### 1. Required accounts/keys

- **Alpaca** (paper trading) — API key + secret from your paper account dashboard.
- **Financial Modeling Prep (FMP)** — sign up at [financialmodelingprep.com](https://financialmodelingprep.com)
  for a free API key (250 req/day free tier). If senate/house trading endpoints return
  "Exclusive endpoint" your free tier doesn't cover it; their Starter plan (~$14/mo) does.
- **Gmail app password** — Google Account > Security > App Passwords (requires
  2-Step Verification enabled on the Gmail account).

### 2. Add GitHub Actions secrets

In this repo: **Settings > Secrets and variables > Actions > New repository secret**,
add each of:

- `ALPACA_API_KEY`
- `ALPACA_SECRET_KEY`
- `FMP_API_KEY`
- `GMAIL_ADDRESS`
- `GMAIL_APP_PASSWORD`
- `EMAIL_TO` (optional — defaults to `GMAIL_ADDRESS`)

The workflow at `.github/workflows/congress-mirror.yml` runs weekdays at
9:30am ET (scheduled for both UTC offsets to handle DST; the script checks
the real Alpaca trading calendar and no-ops on whichever run doesn't land at
actual market open).

### 3. Local testing (optional)

```bash
cp .env.example .env   # fill in values
pip install -r requirements.txt
python -m dotenv run -- python -m congress_mirror.main
```

Or trigger the GitHub Actions workflow manually via the "Run workflow" button
(workflow_dispatch) once secrets are set.

## How the strategy works

1. **Data**: trailing-12-month disclosed trades for all members, pulled from
   Quiver's congress trading API.
2. **Ranking**: each member's disclosed buys/sells are replayed in order
   against actual historical closing prices (via Alpaca market data) to
   simulate a return. Members need at least `ACTIVE_TRADE_THRESHOLD` trades
   (default 5) to qualify as "active." The top `TOP_N` (default 5) by
   simulated return are selected.
3. **Mirroring**: the paper account is fully liquidated and rebuilt each run,
   equal-weighted across the top performers, and equal-weighted again across
   each performer's currently net-long disclosed tickers.
4. **Email**: a summary of rankings, previous positions, and new positions is
   sent to `EMAIL_TO`. Failures also trigger an error email.

## Caveats

- Disclosure amounts are reported as dollar ranges (e.g. "$1,001–$15,000"),
  not exact figures — the midpoint is used as an estimate, so simulated
  returns are approximate, not exact.
- Disclosures lag actual trades by up to 45 days under the STOCK Act, so
  "currently open" positions reflect what's been disclosed, not necessarily
  what the member holds today.
- Quiver's exact field names are based on their published wrapper/docs
  (their docs site blocks unauthenticated fetches) — if `quiver_client.py`
  throws KeyErrors against your plan tier, adjust `FIELD_ALIASES` there.
- This trades a **paper** account only. No real money is involved.
