"""Ranks members of Congress by simulated trailing-12-month return, using their
disclosed trades replayed against actual historical prices."""
from collections import defaultdict
from dataclasses import dataclass, field

from .alpaca_client import AlpacaClient
from .quiver_client import parse_amount_midpoint


@dataclass
class Lot:
    shares: float
    cost_basis: float  # total dollars paid


@dataclass
class MemberSim:
    representative: str
    party: str | None = None
    chamber: str | None = None
    trade_count: int = 0
    capital_deployed: float = 0.0
    realized_gain: float = 0.0
    lots: dict = field(default_factory=lambda: defaultdict(list))  # ticker -> [Lot]

    def open_positions_value(self, alpaca: AlpacaClient) -> dict:
        """{ticker: current_market_value} for net-long holdings remaining."""
        values = {}
        for ticker, lots in self.lots.items():
            shares = sum(l.shares for l in lots)
            if shares <= 0:
                continue
            price = alpaca.get_latest_price(ticker)
            values[ticker] = shares * price
        return values

    def unrealized_gain(self, alpaca: AlpacaClient) -> float:
        total = 0.0
        for ticker, lots in self.lots.items():
            shares = sum(l.shares for l in lots)
            cost = sum(l.cost_basis for l in lots)
            if shares <= 0:
                continue
            price = alpaca.get_latest_price(ticker)
            total += shares * price - cost
        return total

    def total_return_pct(self, alpaca: AlpacaClient) -> float:
        if self.capital_deployed <= 0:
            return 0.0
        return 100.0 * (self.realized_gain + self.unrealized_gain(alpaca)) / self.capital_deployed


def simulate_members(trades: list[dict], alpaca: AlpacaClient) -> dict:
    """Replays each member's disclosed trades chronologically, buying/selling
    at the historical closing price on the transaction date, to build a
    per-member simulated portfolio."""
    trades_sorted = sorted(trades, key=lambda t: t["transaction_date"])
    members: dict[str, MemberSim] = {}

    for trade in trades_sorted:
        rep = trade["representative"]
        ticker = trade["ticker"]
        if not rep or not ticker:
            continue

        sim = members.setdefault(
            rep, MemberSim(representative=rep, party=trade.get("party"), chamber=trade.get("chamber"))
        )
        sim.trade_count += 1

        price = alpaca.get_close_price_on_or_before(ticker, trade["transaction_date"])
        if price is None or price <= 0:
            continue

        amount = parse_amount_midpoint(trade["range"])
        shares = amount / price
        txn_type = (trade["transaction_type"] or "").lower()

        if "purchase" in txn_type or "buy" in txn_type:
            sim.lots[ticker].append(Lot(shares=shares, cost_basis=amount))
            sim.capital_deployed += amount
        elif "sale" in txn_type or "sell" in txn_type:
            _sell_fifo(sim, ticker, shares, price)

    return members


def _sell_fifo(sim: MemberSim, ticker: str, shares_to_sell: float, sale_price: float):
    lots = sim.lots[ticker]
    remaining = shares_to_sell
    while remaining > 0 and lots:
        lot = lots[0]
        if lot.shares <= remaining:
            proceeds = lot.shares * sale_price
            sim.realized_gain += proceeds - lot.cost_basis
            remaining -= lot.shares
            lots.pop(0)
        else:
            fraction = remaining / lot.shares
            cost_portion = lot.cost_basis * fraction
            proceeds = remaining * sale_price
            sim.realized_gain += proceeds - cost_portion
            lot.shares -= remaining
            lot.cost_basis -= cost_portion
            remaining = 0


def rank_top_performers(
    members: dict, alpaca: AlpacaClient, active_threshold: int, top_n: int
) -> list[MemberSim]:
    active = [m for m in members.values() if m.trade_count >= active_threshold and m.capital_deployed > 0]
    ranked = sorted(active, key=lambda m: m.total_return_pct(alpaca), reverse=True)
    return ranked[:top_n]
