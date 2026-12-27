"""Wrapper around the MetaTrader 5 Python package.

The MetaTrader5 package only runs on Windows with the MT5 terminal installed.
It is imported lazily so the rest of the project loads on any operating system.
"""
from dataclasses import dataclass

import pandas as pd
from django.conf import settings


class MT5Error(RuntimeError):
    pass


@dataclass
class AccountSnapshot:
    login: int
    balance: float
    equity: float
    is_demo: bool


class MT5Client:
    def __init__(self):
        try:
            import MetaTrader5 as mt5
        except ImportError as exc:
            raise MT5Error(
                "The MetaTrader5 package is not installed. It requires Windows "
                "and the MT5 terminal."
            ) from exc
        self.mt5 = mt5

    def connect(self) -> AccountSnapshot:
        ok = self.mt5.initialize(
            login=settings.MT5_LOGIN,
            password=settings.MT5_PASSWORD,
            server=settings.MT5_SERVER,
        )
        if not ok:
            raise MT5Error(f"MT5 initialize failed: {self.mt5.last_error()}")
        try:
            return self.snapshot()
        except MT5Error:
            self.shutdown()
            raise

    def snapshot(self) -> AccountSnapshot:
        """Current account figures. Refuses non-demo accounts."""
        info = self.mt5.account_info()
        if info is None:
            raise MT5Error("Could not read account information.")
        is_demo = info.trade_mode == self.mt5.ACCOUNT_TRADE_MODE_DEMO
        if settings.MT5_DEMO_ONLY and not is_demo:
            raise MT5Error("Refusing to run: this is not a demo account.")
        return AccountSnapshot(info.login, info.balance, info.equity, is_demo)

    def shutdown(self):
        self.mt5.shutdown()

    def timeframe(self, name: str):
        attr = f"TIMEFRAME_{name.upper()}"
        if not hasattr(self.mt5, attr):
            raise MT5Error(f"Unknown timeframe: {name}")
        return getattr(self.mt5, attr)

    def list_symbols(self):
        return list(self.mt5.symbols_get() or [])

    def get_rates(self, symbol: str, timeframe, count: int = 2000) -> pd.DataFrame:
        if not self.mt5.symbol_select(symbol, True):
            raise MT5Error(f"Symbol not available: {symbol}")
        rates = self.mt5.copy_rates_from_pos(symbol, timeframe, 1, count)  # start at 1: skip the forming bar
        if rates is None or len(rates) == 0:
            raise MT5Error(f"No price data for {symbol}: {self.mt5.last_error()}")
        df = pd.DataFrame(rates)
        df["time"] = pd.to_datetime(df["time"], unit="s")
        return df.set_index("time")

    def symbol_spec(self, symbol: str) -> dict:
        info = self.mt5.symbol_info(symbol)
        if info is None:
            raise MT5Error(f"No symbol info for {symbol}")
        return {
            "volume_min": info.volume_min,
            "volume_max": info.volume_max,
            "volume_step": info.volume_step,
        }

    def loss_per_lot(self, symbol: str, side: str, price: float, stop_loss: float) -> float:
        """Account-currency loss for 1 lot if the stop is hit."""
        order_type = self.mt5.ORDER_TYPE_BUY if side == "buy" else self.mt5.ORDER_TYPE_SELL
        profit = self.mt5.order_calc_profit(order_type, symbol, 1.0, price, stop_loss)
        if profit is None:
            raise MT5Error(f"Could not calculate loss for {symbol}")
        return abs(profit)

    def open_positions_count(self) -> int:
        return len(self.mt5.positions_get() or [])

    def place_market_order(self, symbol: str, side: str, volume: float, stop_loss: float, magic: int = 20260101):
        tick = self.mt5.symbol_info_tick(symbol)
        if tick is None:
            raise MT5Error(f"No tick for {symbol}")

        if side == "buy":
            price, order_type = tick.ask, self.mt5.ORDER_TYPE_BUY
        else:
            price, order_type = tick.bid, self.mt5.ORDER_TYPE_SELL

        request = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": order_type,
            "price": price,
            "sl": stop_loss,
            "deviation": 20,
            "magic": magic,
            "comment": "bentely_v1",
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self.mt5.ORDER_FILLING_IOC,
        }
        # order_check validates the request fields and that funds are sufficient.
        check = self.mt5.order_check(request)
        if check is None or check.retcode != 0:
            raise MT5Error(f"Order check failed: {check}")

        result = self.mt5.order_send(request)
        if result is None or result.retcode != self.mt5.TRADE_RETCODE_DONE:
            raise MT5Error(f"Order rejected: {result}")
        return result
