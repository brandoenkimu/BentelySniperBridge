from types import SimpleNamespace
from unittest import mock

import numpy as np
import pandas as pd
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from . import services
from .models import DailyBaseline, Signal, Trade, WatchedSymbol
from .mt5_client import AccountSnapshot, MT5Error
from .strategy import Prediction
from .symbols import tradable_forex_symbols


def _df(n=120):
    rng = np.random.default_rng(1)
    return pd.DataFrame({"close": 1.1 + np.cumsum(rng.normal(0, 0.001, n))})


class FakeClient:
    """Stands in for MetaTrader 5 so the whole pipeline runs without a terminal."""

    def __init__(self, equity=1000.0, demo=True):
        self.equity, self.demo, self.orders = equity, demo, []

    def connect(self):
        return self.snapshot()

    def shutdown(self):
        pass

    def snapshot(self):
        return AccountSnapshot(1, self.equity, self.equity, self.demo)

    def timeframe(self, name):
        return name

    def get_rates(self, symbol, timeframe, count=2000):
        if symbol == "BAD":
            raise MT5Error("Symbol not available: BAD")
        return _df()

    def open_positions_count(self):
        return 0

    def symbol_spec(self, symbol):
        return {"volume_min": 0.01, "volume_max": 100.0, "volume_step": 0.01}

    def loss_per_lot(self, symbol, side, price, stop_loss):
        return 100.0

    def place_market_order(self, symbol, side, volume, stop_loss):
        self.orders.append((symbol, side, volume))
        return SimpleNamespace(price=1.1, order=777)


BUY = Prediction("buy", 0.7)


@mock.patch("trading.services.send_message")
class PipelineTests(TestCase):
    @mock.patch("trading.services.predict_next", return_value=BUY)
    def test_signal_is_logged_but_no_order_when_execution_is_off(self, _p, _m):
        client = FakeClient()
        signal, trade = services._cycle(client, "EURUSD", "H1")
        self.assertIsNone(trade)
        self.assertEqual(Signal.objects.count(), 1)
        self.assertEqual(client.orders, [])

    @override_settings(MT5_EXECUTION_ENABLED=True)
    @mock.patch("trading.services.predict_next", return_value=BUY)
    def test_order_is_risk_sized_and_recorded(self, _p, _m):
        client = FakeClient(equity=1000.0)
        _, trade = services._cycle(client, "EURUSD", "H1")
        self.assertIsNotNone(trade)
        self.assertAlmostEqual(trade.volume, 0.05)  # 0.5% of 1000 = 5, at 100 loss per lot
        self.assertEqual(Trade.objects.count(), 1)

    @override_settings(MT5_EXECUTION_ENABLED=True)
    @mock.patch("trading.services.predict_next", return_value=BUY)
    def test_ten_dollar_account_skips_trade_instead_of_over_risking(self, _p, _m):
        client = FakeClient(equity=10.0)
        _, trade = services._cycle(client, "EURUSD", "H1")
        self.assertIsNone(trade)
        self.assertEqual(client.orders, [])

    @override_settings(MT5_EXECUTION_ENABLED=True)
    @mock.patch("trading.services.predict_next", return_value=BUY)
    def test_daily_loss_stop_blocks_new_orders(self, _p, _m):
        DailyBaseline.objects.create(day=timezone.now().date(), start_equity=2000.0)
        client = FakeClient(equity=1000.0)  # down 50% on the day
        _, trade = services._cycle(client, "EURUSD", "H1")
        self.assertIsNone(trade)
        self.assertEqual(client.orders, [])

    @override_settings(MT5_EXECUTION_ENABLED=True)
    @mock.patch("trading.services.predict_next", return_value=BUY)
    def test_non_demo_account_is_refused(self, _p, _m):
        with self.assertRaises(MT5Error):
            services._cycle(FakeClient(demo=False), "EURUSD", "H1")

    @mock.patch("trading.services.predict_next", return_value=Prediction("hold", 0.5))
    def test_watchlist_runs_only_enabled_symbols_and_isolates_errors(self, _p, _m):
        WatchedSymbol.objects.create(symbol="EURUSD", timeframe="H1", enabled=True)
        WatchedSymbol.objects.create(symbol="BAD", timeframe="H1", enabled=True)
        WatchedSymbol.objects.create(symbol="GBPUSD", timeframe="H1", enabled=False)
        with mock.patch("trading.services.MT5Client", return_value=FakeClient()):
            results = services.run_watchlist()
        self.assertEqual(len(results), 2)
        errors = [r for r in results if r[3] is not None]
        self.assertEqual(len(errors), 1)
        self.assertEqual(Signal.objects.count(), 1)


class SymbolSyncTests(SimpleTestCase):
    def test_keeps_only_tradable_forex_symbols(self):
        infos = [
            SimpleNamespace(name="EURUSD", path="Forex\\Majors\\EURUSD", trade_mode=4),
            SimpleNamespace(name="GBPUSDm", path="Forex\\Cent\\GBPUSDm", trade_mode=4),
            SimpleNamespace(name="USDTRY", path="Forex\\Exotics\\USDTRY", trade_mode=0),  # trading disabled
            SimpleNamespace(name="US30", path="Indices\\US30", trade_mode=4),
        ]
        self.assertEqual(tradable_forex_symbols(infos), ["EURUSD", "GBPUSDm"])
