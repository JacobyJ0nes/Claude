"""Entry point: run every weekday at market open.

1. Check it's actually market open (via Alpaca's trading calendar, DST-safe).
2. Pull trailing-12-month congress trading disclosures from Quiver.
3. Simulate each active member's return, rank the top performers.
4. Rebalance the Alpaca paper account to equal-weight mirror their open positions.
5. Email a summary. On any failure, still try to email an error report.
"""
import sys
import traceback

from .alpaca_client import AlpacaClient
from .config import Config
from .emailer import build_summary, send_email
from .quiver_client import QuiverClient
from .ranking import rank_top_performers, simulate_members


def run():
    config = Config()
    alpaca = AlpacaClient(config)

    if not alpaca.is_near_market_open(config.MARKET_OPEN_TOLERANCE_MINUTES):
        print("Not near market open right now; exiting without action.")
        return

    quiver = QuiverClient(config)
    trades = quiver.fetch_recent_trades(config.LOOKBACK_DAYS)
    members = simulate_members(trades, alpaca)
    top_members = rank_top_performers(
        members, alpaca, config.ACTIVE_TRADE_THRESHOLD, config.TOP_N
    )

    if not top_members:
        send_email(
            config,
            "Congress Mirror: no active members found",
            "No members met the activity threshold this run; no trades were made.",
        )
        return

    from .portfolio import build_target_weights, rebalance

    target_weights = build_target_weights(top_members, alpaca)
    result = rebalance(alpaca, target_weights)
    summary = build_summary(top_members, result, alpaca)
    send_email(config, "Congress Trading Mirror - Daily Summary", summary)
    print(summary)


def main():
    try:
        run()
    except Exception:
        error_text = traceback.format_exc()
        print(error_text, file=sys.stderr)
        try:
            config = Config()
            send_email(config, "Congress Mirror FAILED", error_text)
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
