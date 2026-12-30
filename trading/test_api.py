from unittest import mock
import json
from datetime import datetime, timedelta, timezone as tz

from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User

from . import warehouse
from .models import BrokerAccount, EquitySnapshot, PriceBar, Signal, Trade, WatchedSymbol

T0 = int(datetime(2026, 12, 1, 10, 0, tzinfo=tz.utc).timestamp())
H = 3600


def make_account(user, login="1234567", server="Demo"):
    account = BrokerAccount(user=user, label="Main", broker="Broker", server=server, login=login)
    token, account.token_hash, account.token_prefix = BrokerAccount.new_token()
    account.save()
    return account, token


class ApiTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("u", password="Str0ng-pass-123", role="regular")
        self.account, self.token = make_account(self.user)

    def post(self, name, body, token=None):
        return self.client.post(reverse(f"api:{name}"), json.dumps(body), content_type="application/json",
                                HTTP_AUTHORIZATION=f"Bearer {token or self.token}")

    def test_token_is_required_and_checked(self):
        self.assertEqual(self.client.post(reverse("api:heartbeat"), "{}", content_type="application/json").status_code, 401)
        self.assertEqual(self.post("heartbeat", {}, token="bsb_wrong").status_code, 401)

    def test_token_is_stored_hashed(self):
        self.assertNotEqual(self.account.token_hash, self.token)
        self.assertEqual(len(self.account.token_hash), 64)
        self.assertTrue(self.token.startswith(self.account.token_prefix))

    def test_inactive_account_cannot_connect(self):
        self.account.is_active = False
        self.account.save()
        self.assertEqual(self.post("heartbeat", {}).status_code, 401)

    def test_rotating_the_token_kills_the_old_one(self):
        new = self.account.rotate_token()
        self.assertEqual(self.post("heartbeat", {}).status_code, 401)
        self.assertEqual(self.post("heartbeat", {}, token=new).status_code, 200)

    def test_heartbeat_marks_account_online(self):
        self.assertEqual(self.account.status, "never")
        self.post("heartbeat", {})
        self.account.refresh_from_db()
        self.assertEqual(self.account.status, "online")

    def test_config_lists_enabled_symbols_and_demo_only(self):
        WatchedSymbol.objects.create(symbol="EURUSD", timeframe="H1", enabled=True)
        WatchedSymbol.objects.create(symbol="GBPUSD", timeframe="H1", enabled=False)
        response = self.client.get(reverse("api:config"), HTTP_AUTHORIZATION=f"Bearer {self.token}")
        data = response.json()
        self.assertTrue(data["demo_only"])
        self.assertEqual(data["symbols"], [{"symbol": "EURUSD", "timeframe": "H1", "model": "logistic"}])
        self.assertEqual(data["models_allowed"], ["logistic", "gbm"])
        self.assertIn("risk_per_trade", data["risk"])

    def test_snapshot_is_saved_and_cached_on_the_account(self):
        response = self.post("snapshot", {"balance": 10000, "equity": 10012.5, "open_positions": 1, "leverage": 500, "currency": "usd"})
        self.assertEqual(response.status_code, 201)
        self.account.refresh_from_db()
        self.assertEqual((self.account.equity, self.account.open_positions, self.account.leverage, self.account.currency), (10012.5, 1, 500, "USD"))
        self.assertEqual(EquitySnapshot.objects.count(), 1)

    def test_bad_numbers_are_rejected(self):
        for body in ({"balance": "abc", "equity": 1}, {"balance": -5, "equity": 1}, {"balance": 1}, {"balance": float("inf"), "equity": 1}):
            self.assertEqual(self.post("snapshot", body).status_code, 400, body)

    def test_invalid_json_is_rejected(self):
        response = self.client.post(reverse("api:snapshot"), "{not json", content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {self.token}")
        self.assertEqual(response.status_code, 400)

    def test_wrong_method_is_rejected(self):
        self.assertEqual(self.client.get(reverse("api:snapshot"), HTTP_AUTHORIZATION=f"Bearer {self.token}").status_code, 405)

    def test_bars_are_upserted_not_duplicated(self):
        bar = lambda i, c: {"time": T0 + i * H, "open": 1.1, "high": 1.2, "low": 1.0, "close": c, "volume": 5}
        self.post("bars", {"symbol": "EURUSD", "timeframe": "H1", "bars": [bar(0, 1.10), bar(1, 1.11)]})
        self.post("bars", {"symbol": "EURUSD", "timeframe": "H1", "bars": [bar(1, 1.15)]})
        self.assertEqual(PriceBar.objects.count(), 2)
        self.assertEqual(PriceBar.objects.get(time=datetime.fromtimestamp(T0 + H, tz=tz.utc)).close, 1.15)

    def test_bar_limits_and_symbol_validation(self):
        bar = {"time": T0, "open": 1, "high": 1, "low": 1, "close": 1}
        self.assertEqual(self.post("bars", {"symbol": "EURUSD", "timeframe": "H1", "bars": [bar] * 501}).status_code, 400)
        self.assertEqual(self.post("bars", {"symbol": "EUR USD;DROP", "timeframe": "H1", "bars": [bar]}).status_code, 400)
        self.assertEqual(self.post("bars", {"symbol": "EURUSD", "timeframe": "X9", "bars": [bar]}).status_code, 400)

    def _signal(self, direction, price=1.10):
        return self.post("signals", {"symbol": "EURUSD", "timeframe": "H1", "direction": direction, "probability_up": 0.7,
                                     "price": price, "bar_time": T0})

    def _next_bar(self, close):
        return self.post("bars", {"symbol": "EURUSD", "timeframe": "H1", "bars": [
            {"time": T0 + H, "open": 1.1, "high": 1.2, "low": 1.0, "close": close}]})

    def test_buy_signal_is_scored_when_the_next_bar_closes(self):
        self.assertEqual(self._signal("buy").status_code, 201)
        self.assertIsNone(Signal.objects.get().hit)
        self.assertEqual(self._next_bar(1.11).json()["signals_scored"], 1)
        signal = Signal.objects.get()
        self.assertTrue(signal.hit)
        self.assertAlmostEqual(signal.outcome_return, (1.11 - 1.10) / 1.10)

    def test_sell_signal_hits_when_price_falls_and_misses_when_it_rises(self):
        self._signal("sell")
        self._next_bar(1.09)
        self.assertTrue(Signal.objects.get().hit)
        Signal.objects.all().delete()
        self._signal("sell")
        self._next_bar(1.12)
        self.assertFalse(Signal.objects.get().hit)

    def test_hold_signals_are_never_scored(self):
        self._signal("hold")
        self.assertEqual(self._next_bar(1.2).json()["signals_scored"], 0)
        self.assertIsNone(Signal.objects.get().hit)

    def test_signal_validation(self):
        self.assertEqual(self._signal("moon").status_code, 400)
        self.assertEqual(self.post("signals", {"symbol": "EURUSD", "timeframe": "H1", "direction": "buy", "probability_up": 1.5, "price": 1}).status_code, 400)

    def test_live_trades_are_rejected_and_demo_trades_saved(self):
        trade = {"symbol": "EURUSD", "side": "buy", "volume": 0.1, "entry_price": 1.1, "stop_loss": 1.09, "ticket": 5}
        self.assertEqual(self.post("trades", dict(trade, mode="live")).status_code, 400)
        self.assertEqual(Trade.objects.count(), 0)
        self.assertEqual(self.post("trades", dict(trade, mode="demo")).status_code, 201)
        self.assertEqual(Trade.objects.get().account, self.account)


class ScopingTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user("a", password="x", role="vip")
        self.b = User.objects.create_user("b", password="x", role="vip")
        self.admin = User.objects.create_user("adm", password="x", role="admin")
        self.acc_a, _ = make_account(self.a)
        self.acc_b, _ = make_account(self.b, login="7654321")
        mk = lambda acc: Signal.objects.create(account=acc, symbol="EURUSD", timeframe="H1", direction="buy", probability_up=.7, price=1)
        self.sig_platform, self.sig_a, self.sig_b = mk(None), mk(self.acc_a), mk(self.acc_b)

    def test_members_see_platform_and_own_signals_only(self):
        self.assertEqual(set(warehouse.signals_for(self.a)), {self.sig_platform, self.sig_a})
        self.assertEqual(set(warehouse.signals_for(self.b)), {self.sig_platform, self.sig_b})

    def test_admin_sees_everything(self):
        self.assertEqual(warehouse.signals_for(self.admin).count(), 3)
        self.assertEqual(warehouse.accounts_for(self.admin).count(), 2)

    def test_members_only_see_their_own_accounts_and_snapshots(self):
        EquitySnapshot.objects.create(account=self.acc_a, balance=1, equity=1)
        EquitySnapshot.objects.create(account=self.acc_b, balance=1, equity=1)
        self.assertEqual(list(warehouse.accounts_for(self.a)), [self.acc_a])
        self.assertEqual(warehouse.snapshots_for(self.a).count(), 1)


class MiningMathTests(SimpleTestCase):
    def test_wilson_interval_brackets_the_rate_and_narrows_with_more_data(self):
        lo, hi = warehouse.wilson(60, 100)
        self.assertLess(lo, 0.6)
        self.assertGreater(hi, 0.6)
        lo2, hi2 = warehouse.wilson(600, 1000)
        self.assertLess(hi2 - lo2, hi - lo)
        self.assertEqual(warehouse.wilson(0, 0), (0.0, 0.0))

    def test_verdicts_are_conservative(self):
        self.assertEqual(warehouse.verdict(10, 0.6, 0.99), "Too few signals")
        self.assertEqual(warehouse.verdict(100, *warehouse.wilson(52, 100)), "No edge detected")
        self.assertEqual(warehouse.verdict(1000, *warehouse.wilson(600, 1000)), "Above chance, before costs")
        self.assertEqual(warehouse.verdict(1000, *warehouse.wilson(400, 1000)), "Below chance")


class HitRateTests(TestCase):
    def test_hit_rates_group_by_symbol_timeframe_and_direction(self):
        for hit in (True, True, False):
            Signal.objects.create(symbol="EURUSD", timeframe="H1", direction="buy", probability_up=.7, price=1, hit=hit, outcome_return=0.001 if hit else -0.001)
        rows = warehouse.hit_rates(Signal.objects.all())
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["n"], rows[0]["hits"]), (3, 2))
        self.assertEqual(rows[0]["verdict"], "Too few signals")


class PaidAccessTests(TestCase):
    def post(self, token, name, body):
        return self.client.post(reverse(f"api:{name}"), json.dumps(body), content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_free_accounts_get_402_with_a_helpful_message(self):
        free = User.objects.create_user("free", password="x")
        _, token = make_account(free)
        for response in (self.post(token, "heartbeat", {}), self.client.get(reverse("api:config"), HTTP_AUTHORIZATION=f"Bearer {token}")):
            self.assertEqual(response.status_code, 402)
            self.assertIn("paid plan", response.json()["error"])

    def test_paying_unlocks_the_api_immediately(self):
        from billing.models import Plan, grant_subscription
        user = User.objects.create_user("later", password="x")
        _, token = make_account(user)
        self.assertEqual(self.post(token, "heartbeat", {}).status_code, 402)
        grant_subscription(user, Plan.objects.get(code="regular"))
        self.assertEqual(self.post(token, "heartbeat", {}).status_code, 200)

    def test_config_gives_each_plan_only_the_models_it_has(self):
        WatchedSymbol.objects.create(symbol="EURUSD", timeframe="H1", enabled=True, model="qvc")
        for role, expected in (("regular", "logistic"), ("vvip", "qvc")):
            user = User.objects.create_user(f"u_{role}", password="x", role=role)
            _, token = make_account(user)
            data = self.client.get(reverse("api:config"), HTTP_AUTHORIZATION=f"Bearer {token}").json()
            self.assertEqual(data["symbols"][0]["model"], expected, role)

    @mock.patch("trading.api.notify_user")
    def test_signals_and_trades_alert_the_owner_but_repeated_holds_do_not(self, notify):
        user = User.objects.create_user("ann", password="x", role="regular")
        _, token = make_account(user)
        sig = {"symbol": "EURUSD", "timeframe": "H1", "probability_up": 0.7, "price": 1.1}
        self.post(token, "signals", dict(sig, direction="buy"))
        self.post(token, "signals", dict(sig, direction="hold"))  # buy dropped to hold: one notice
        self.post(token, "signals", dict(sig, direction="hold"))  # still holding: silent
        self.assertEqual(notify.call_count, 2)
        self.assertIn("HOLD (was BUY)", notify.call_args.args[1])
        self.assertEqual(notify.call_args.args[2], "signal")
        self.post(token, "trades", {"symbol": "EURUSD", "side": "buy", "volume": 0.1, "entry_price": 1.1, "stop_loss": 1.09, "ticket": 5})
        self.assertEqual(notify.call_args.args[2], "trade")

    @mock.patch("trading.api.notify_user", side_effect=RuntimeError("telegram down"))
    def test_an_alert_failure_never_fails_the_upload(self, _n):
        user = User.objects.create_user("ann", password="x", role="regular")
        _, token = make_account(user)
        response = self.post(token, "signals", {"symbol": "EURUSD", "timeframe": "H1", "direction": "buy", "probability_up": 0.7, "price": 1.1})
        self.assertEqual(response.status_code, 201)
