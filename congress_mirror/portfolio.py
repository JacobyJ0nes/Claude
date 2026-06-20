"""Rebalances the Alpaca paper account to equal-weight mirror the top
performers' currently open disclosed positions."""
from collections import defaultdict

from .alpaca_client import AlpacaClient
from .ranking import MemberSim


def build_target_weights(top_members: list[MemberSim], alpaca: AlpacaClient) -> dict:
    """Equal weight across members; within each member, equal weight across
    that member's open tickers. Returns {ticker: weight} summing to 1.0."""
    if not top_members:
        return {}

    weight_per_member = 1.0 / len(top_members)
    target: dict[str, float] = defaultdict(float)

    for member in top_members:
        positions = member.open_positions_value(alpaca)
        if not positions:
            continue
        weight_per_ticker = weight_per_member / len(positions)
        for ticker in positions:
            target[ticker] += weight_per_ticker

    return dict(target)


def rebalance(alpaca: AlpacaClient, target_weights: dict) -> dict:
    """Liquidates all current positions and re-buys to match target weights
    against current account equity. Returns a summary dict for the email report."""
    equity_before = alpaca.get_account_equity()
    previous_positions = alpaca.get_current_positions()

    alpaca.liquidate_all_positions()

    orders_placed = {}
    for ticker, weight in target_weights.items():
        notional = equity_before * weight
        alpaca.buy_notional(ticker, notional)
        orders_placed[ticker] = notional

    return {
        "equity_before": equity_before,
        "previous_positions": previous_positions,
        "orders_placed": orders_placed,
    }
