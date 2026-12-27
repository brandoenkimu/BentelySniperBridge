from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase

from . import agent
from .strategy import Prediction

ROOT = Path(__file__).resolve().parent.parent
RISK = {"risk_per_trade": 0.005, "max_daily_loss_pct": 0.02, "max_open_positions": 1, "confidence_threshold": 0.6}


class FakeApi:
    def __init__(self):
        self.posts = []

    def get(self, path):
        return {"symbols": [{"symbol": "EURUSD", "timeframe": "H1"}], "risk": RISK}

    def post(self, path, payload):
        self.posts.append((path, payload))
        return {"ok": True}

    def paths(self):
        return [p for p, _ in self.posts]


class FakeMt5:
    def __init__(self, demo=True, equity=1000.0):
        self.demo, self.equity, self.placed = demo, equity, []

    def account(self):
        return {"demo": self.demo, "balance": self.equity, "equity": self.equity, "margin_free": self.equity, "leverage": 500, "currency": "USD"}

    def closed_bars(self, symbol, timeframe, count=1500):
        close, bars = 1.10, []
        for i in range(200):
            close *= 1.0005 if i % 3 else 0.9992
            bars.append({"time": 1_700_000_000 + i * 3600, "open": close, "high": close * 1.001, "low": close * 0.999, "close": close, "volume": 10})
        return bars

    def positions_total(self):
        return 0

    def spec(self, symbol):
        return {"min": 0.01, "max": 100.0, "step": 0.01}

    def loss_per_lot(self, symbol, side, price, stop):
        return 100.0

    def place(self, symbol, side, volume, stop):
        self.placed.append((symbol, side, volume))
        return {"price": 1.1, "ticket": 4242}


class AgentTests(SimpleTestCase):
    def test_strategy_and_risk_copies_match_the_website_versions(self):
        for name in ("strategy.py", "risk.py", "quantum.py", "mlmodels.py", "modelinfo.py"):
            self.assertEqual((ROOT / "bridge_agent" / name).read_text(), (ROOT / "trading" / name).read_text(), name)

    def test_one_cycle_pushes_snapshot_bars_and_signal_but_no_order_by_default(self):
        api, mt5 = FakeApi(), FakeMt5()
        agent.Agent(api, mt5, execute=False, log=lambda *_: None).run_once()
        self.assertEqual(api.paths(), ["heartbeat", "snapshot", "bars", "signals"])
        signal = dict(api.posts)["signals"]
        self.assertIn(signal["direction"], {"buy", "sell", "hold"})
        self.assertEqual(signal["bar_time"], 1_700_000_000 + 199 * 3600)
        self.assertEqual(mt5.placed, [])

    @mock.patch("bridge_agent.agent.predict_next", return_value=Prediction("buy", 0.7))
    def test_order_is_placed_and_reported_when_execution_is_enabled(self, _p):
        api, mt5 = FakeApi(), FakeMt5()
        agent.Agent(api, mt5, execute=True, log=lambda *_: None).run_once()
        self.assertEqual(len(mt5.placed), 1)
        self.assertAlmostEqual(mt5.placed[0][2], 0.05)
        self.assertEqual(api.paths()[-1], "trades")
        self.assertEqual(dict(api.posts)["trades"]["mode"], "demo")

    @mock.patch("bridge_agent.agent.predict_next", return_value=Prediction("buy", 0.7))
    def test_ten_dollar_account_skips_the_trade(self, _p):
        api, mt5 = FakeApi(), FakeMt5(equity=10.0)
        agent.Agent(api, mt5, execute=True, log=lambda *_: None).run_once()
        self.assertEqual(mt5.placed, [])
        self.assertNotIn("trades", api.paths())

    def test_non_demo_account_is_refused_before_anything_is_sent(self):
        api = FakeApi()
        with self.assertRaises(RuntimeError):
            agent.Agent(api, FakeMt5(demo=False), execute=True, log=lambda *_: None).run_once()
        self.assertEqual(api.posts, [])

    def test_one_failing_symbol_does_not_stop_the_cycle(self):
        mt5 = FakeMt5()
        mt5.closed_bars = mock.Mock(side_effect=RuntimeError("no data"))
        logs = []
        results = agent.Agent(FakeApi(), mt5, execute=False, log=logs.append).run_once()
        self.assertEqual(results, [])
        self.assertTrue(any("no data" in line for line in logs))
