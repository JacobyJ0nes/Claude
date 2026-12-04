"""Environment-driven configuration. All secrets come from env vars / GitHub Actions secrets,
never hardcoded."""
import os


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


class Config:
    # Alpaca paper trading
    ALPACA_API_KEY = _required("ALPACA_API_KEY")
    ALPACA_SECRET_KEY = _required("ALPACA_SECRET_KEY")
    ALPACA_PAPER = True

    # Financial Modeling Prep (congress trading disclosures — free tier at financialmodelingprep.com)
    FMP_API_KEY = _required("FMP_API_KEY")

    # Email (Gmail SMTP with app password)
    GMAIL_ADDRESS = _required("GMAIL_ADDRESS")
    GMAIL_APP_PASSWORD = _required("GMAIL_APP_PASSWORD")
    EMAIL_TO = os.environ.get("EMAIL_TO", GMAIL_ADDRESS)

    # Strategy parameters
    TOP_N = int(os.environ.get("TOP_N", "5"))
    ACTIVE_TRADE_THRESHOLD = int(os.environ.get("ACTIVE_TRADE_THRESHOLD", "5"))
    LOOKBACK_DAYS = int(os.environ.get("LOOKBACK_DAYS", "365"))
    MARKET_OPEN_TOLERANCE_MINUTES = int(os.environ.get("MARKET_OPEN_TOLERANCE_MINUTES", "20"))
