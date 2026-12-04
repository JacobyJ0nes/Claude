"""Client for the Financial Modeling Prep (FMP) congress trading API.

Both Senate and House trading disclosures are available. FMP returns
structured JSON directly, no scraping required. Sign up for a free API key
at https://financialmodelingprep.com — 250 req/day on the free tier, more
than enough for a once-daily run.

Endpoints used:
  GET /stable/senate-trading?apikey=KEY&page=N
  GET /stable/house-trading?apikey=KEY&page=N

If your free-tier key returns a 403 / "Exclusive endpoint" error, the
senate/house trading endpoints require a paid plan on your account tier.
"""
from datetime import datetime, timedelta

import requests

from .config import Config


class FmpClient:
    BASE_URL = "https://financialmodelingprep.com"

    def __init__(self, config: Config):
        self.api_key = config.FMP_API_KEY
        self.session = requests.Session()

    def _get(self, path: str, params: dict) -> list:
        params["apikey"] = self.api_key
        resp = self.session.get(f"{self.BASE_URL}{path}", params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict) and "Error Message" in data:
            raise RuntimeError(f"FMP API error: {data['Error Message']}")
        return data if isinstance(data, list) else []

    def fetch_recent_trades(self, lookback_days: int, max_pages: int = 50) -> list[dict]:
        """Pages through Senate and House trading disclosures for the trailing
        `lookback_days` and returns a unified normalized list."""
        cutoff = datetime.utcnow() - timedelta(days=lookback_days)
        all_trades = []

        for endpoint in ["/stable/senate-trading", "/stable/house-trading"]:
            chamber = "Senate" if "senate" in endpoint else "House"
            for page in range(0, max_pages):
                batch = self._get(endpoint, {"page": page})
                if not batch:
                    break

                page_has_recent = False
                for record in batch:
                    txn_date = _parse_date(record.get("transactionDate") or record.get("date"))
                    if txn_date is None:
                        continue
                    if txn_date < cutoff:
                        continue
                    page_has_recent = True

                    all_trades.append(
                        {
                            "representative": record.get("senator") or record.get("representative"),
                            "ticker": record.get("ticker") or record.get("asset"),
                            "transaction_date": txn_date,
                            "transaction_type": record.get("type") or record.get("transaction"),
                            "range": record.get("amount"),
                            "party": record.get("party"),
                            "chamber": chamber,
                        }
                    )

                if not page_has_recent:
                    break

        return all_trades


def _parse_date(raw) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def parse_amount_midpoint(range_str: str | None) -> float:
    """FMP amount field is a dollar range string, e.g. '$1,001 - $15,000'.
    Use midpoint as the best available estimate."""
    if not range_str:
        return 0.0
    cleaned = range_str.replace("$", "").replace(",", "")
    parts = [p.strip() for p in cleaned.split("-")]
    try:
        numbers = [float(p) for p in parts if p]
    except ValueError:
        return 0.0
    return sum(numbers) / len(numbers) if numbers else 0.0
