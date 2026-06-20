"""Thin wrapper around the Alpaca paper trading account: account/position info,
market clock, historical prices, and full rebalancing to a target weight set."""
from datetime import datetime, timedelta

from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestTradeRequest, StockBarsRequest
from alpaca.data.timeframe import TimeFrame
from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, GetCalendarRequest
from alpaca.trading.enums import OrderSide, TimeInForce

from .config import Config


class AlpacaClient:
    def __init__(self, config: Config):
        self.trading = TradingClient(
            config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY, paper=config.ALPACA_PAPER
        )
        self.data = StockHistoricalDataClient(config.ALPACA_API_KEY, config.ALPACA_SECRET_KEY)

    def get_clock(self):
        return self.trading.get_clock()

    def is_near_market_open(self, tolerance_minutes: int) -> bool:
        """True if `now` is within tolerance_minutes of today's actual market open.
        Uses the trading calendar (not a hardcoded ET offset) so it's correct across
        DST and holidays."""
        clock = self.get_clock()
        now = clock.timestamp
        today = now.date()
        calendar = self.trading.get_calendar(
            GetCalendarRequest(start=today, end=today)
        )
        if not calendar:
            return False  # not a trading day
        session_open = calendar[0].open  # naive datetime, Eastern local time
        now_naive = now.replace(tzinfo=None)  # clock.timestamp is also Eastern local
        delta_minutes = abs((now_naive - session_open).total_seconds()) / 60
        return delta_minutes <= tolerance_minutes

    def get_account_equity(self) -> float:
        account = self.trading.get_account()
        return float(account.equity)

    def get_current_positions(self) -> dict:
        """Returns {symbol: market_value} for all open positions."""
        positions = self.trading.get_all_positions()
        return {p.symbol: float(p.market_value) for p in positions}

    def get_latest_price(self, symbol: str) -> float:
        req = StockLatestTradeRequest(symbol_or_symbols=symbol)
        trade = self.data.get_stock_latest_trade(req)[symbol]
        return float(trade.price)

    def get_close_price_on_or_before(self, symbol: str, target_date: datetime) -> float | None:
        """Daily close price on the given date, falling back to the most recent
        prior trading day if the market was closed."""
        start = target_date - timedelta(days=7)
        end = target_date + timedelta(days=1)
        req = StockBarsRequest(
            symbol_or_symbols=symbol,
            timeframe=TimeFrame.Day,
            start=start,
            end=end,
        )
        try:
            bars = self.data.get_stock_bars(req)[symbol]
        except KeyError:
            return None
        if not bars:
            return None
        # bars are sorted ascending by time; take the last one on/before target_date
        eligible = [b for b in bars if b.timestamp.date() <= target_date.date()]
        chosen = eligible[-1] if eligible else bars[0]
        return float(chosen.close)

    def liquidate_all_positions(self):
        self.trading.close_all_positions(cancel_orders=True)

    def buy_notional(self, symbol: str, notional_dollars: float):
        if notional_dollars <= 1.0:
            return
        order = MarketOrderRequest(
            symbol=symbol,
            notional=round(notional_dollars, 2),
            side=OrderSide.BUY,
            time_in_force=TimeInForce.DAY,
        )
        self.trading.submit_order(order)
