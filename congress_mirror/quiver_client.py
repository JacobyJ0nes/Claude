"""Client for the Quiver Quantitative congress trading API.

NOTE: Quiver's docs page blocks unauthenticated access, so the exact field
names below are based on their published Python wrapper and search-indexed
docs, not a live response. If fields come back named differently for your
plan tier, adjust FIELD_ALIASES below rather than the rest of the pipeline.
"""
from datetime import datetime, timedelta

import requests

from .config import Config

FIELD_ALIASES = {
    "representative": ["Representative", "Name", "Senator"],
    "bioguide_id": ["BioGuideID", "BioguideID"],
    "ticker": ["Ticker"],
    "transaction_date": ["TransactionDate", "Date"],
    "report_date": ["ReportDate"],
    "transaction_type": ["Transaction", "Type"],
    "range": ["Range", "Amount"],
    "party": ["Party"],
    "chamber": ["House", "Chamber"],
}


def _get_field(record: dict, key: str):
    for alias in FIELD_ALIASES[key]:
        if alias in record:
            return record[alias]
    return None


class QuiverClient:
    def __init__(self, config: Config):
        self.base_url = config.QUIVER_BASE_URL
        self.session = requests.Session()
        self.session.headers.update(
            {"Authorization": f"Bearer {config.QUIVER_API_KEY}", "Accept": "application/json"}
        )

    def fetch_recent_trades(self, lookback_days: int, max_pages: int = 50) -> list[dict]:
        """Paginates /live/congresstrading and returns normalized trade dicts
        covering the trailing `lookback_days`. Stops once a page's trades are
        entirely older than the cutoff."""
        cutoff = datetime.utcnow() - timedelta(days=lookback_days)
        trades = []
        page = 1
        while page <= max_pages:
            resp = self.session.get(
                f"{self.base_url}/live/congresstrading", params={"page": page}
            )
            resp.raise_for_status()
            batch = resp.json()
            if not batch:
                break

            page_has_recent = False
            for record in batch:
                raw_date = _get_field(record, "transaction_date")
                if not raw_date:
                    continue
                try:
                    txn_date = datetime.fromisoformat(str(raw_date)[:10])
                except ValueError:
                    continue
                if txn_date < cutoff:
                    continue
                page_has_recent = True
                trades.append(
                    {
                        "representative": _get_field(record, "representative"),
                        "bioguide_id": _get_field(record, "bioguide_id"),
                        "ticker": _get_field(record, "ticker"),
                        "transaction_date": txn_date,
                        "transaction_type": _get_field(record, "transaction_type"),
                        "range": _get_field(record, "range"),
                        "party": _get_field(record, "party"),
                        "chamber": _get_field(record, "chamber"),
                    }
                )

            if not page_has_recent:
                break
            page += 1

        return trades


def parse_amount_midpoint(range_str: str | None) -> float:
    """Disclosure amounts are reported as ranges, e.g. '$1,001 - $15,000'.
    Use the midpoint as the best available estimate of trade size."""
    if not range_str:
        return 0.0
    cleaned = range_str.replace("$", "").replace(",", "")
    parts = [p.strip() for p in cleaned.split("-")]
    try:
        numbers = [float(p) for p in parts if p]
    except ValueError:
        return 0.0
    if not numbers:
        return 0.0
    return sum(numbers) / len(numbers)
