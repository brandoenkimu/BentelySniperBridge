from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from trading.models import BrokerAccount, EquitySnapshot, PriceBar, Signal

FORM = {"label": "Main", "broker": "MetaQuotes", "server": "MetaQuotes-Demo", "login": "117327951", "currency": "usd"}


class BrokerAccountTests(TestCase):
    def login(self, role="starter", name="m"):
        user = User.objects.create_user(name, password="Str0ng-pass-123", role=role)
        self.client.force_login(user)
        return user

    def test_register_shows_token_once_and_stores_only_a_hash(self):
        user = self.login()
        response = self.client.post(reverse("core:brokers"), FORM, follow=True)
        self.assertContains(response, "bsb_")
        account = BrokerAccount.objects.get(user=user)
        self.assertEqual(account.currency, "USD")
        self.assertNotIn("bsb_", account.token_hash)
        again = self.client.get(reverse("core:broker_detail", args=[account.pk]))
        self.assertNotRegex(again.content.decode(), r"bsb_[A-Za-z0-9_-]{20,}")  # only the short hint is shown
        self.assertNotContains(again, "Your connection token")

    def test_account_limits_follow_the_role(self):
        self.login("starter")
        self.client.post(reverse("core:brokers"), FORM)
        self.client.post(reverse("core:brokers"), dict(FORM, login="117327952"))
        self.assertEqual(BrokerAccount.objects.count(), 1)

        self.login("regular", "r")
        for n in range(3):
            self.client.post(reverse("core:brokers"), dict(FORM, login=f"20000{n}0"))
        self.assertEqual(BrokerAccount.objects.filter(user__username="r").count(), 2)

    def test_passwords_and_junk_are_rejected_as_account_numbers(self):
        self.login()
        for value in ("MyP@ssw0rd!", "abc123", "12"):
            response = self.client.post(reverse("core:brokers"), dict(FORM, login=value))
            self.assertContains(response, "numeric MT5 account number")
        self.assertEqual(BrokerAccount.objects.count(), 0)

    def test_duplicate_account_is_rejected(self):
        self.login("vip")
        self.client.post(reverse("core:brokers"), FORM)
        response = self.client.post(reverse("core:brokers"), FORM)
        self.assertContains(response, "already registered")
        self.assertEqual(BrokerAccount.objects.count(), 1)

    def test_other_members_cannot_open_my_account_but_admin_can(self):
        owner = self.login(name="owner")
        self.client.post(reverse("core:brokers"), FORM)
        account = BrokerAccount.objects.get(user=owner)
        self.client.force_login(User.objects.create_user("intruder", password="Str0ng-pass-123"))
        self.assertEqual(self.client.get(reverse("core:broker_detail", args=[account.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("core:broker_delete", args=[account.pk])).status_code, 404)
        self.client.force_login(User.objects.create_user("boss", password="Str0ng-pass-123", role="admin"))
        self.assertEqual(self.client.get(reverse("core:broker_detail", args=[account.pk])).status_code, 200)

    def test_rotate_token_and_delete_cascades_data(self):
        user = self.login()
        self.client.post(reverse("core:brokers"), FORM)
        account = BrokerAccount.objects.get(user=user)
        old = account.token_hash
        response = self.client.post(reverse("core:broker_rotate", args=[account.pk]), follow=True)
        self.assertContains(response, "bsb_")
        account.refresh_from_db()
        self.assertNotEqual(account.token_hash, old)
        EquitySnapshot.objects.create(account=account, balance=1, equity=1)
        Signal.objects.create(account=account, symbol="EURUSD", timeframe="H1", direction="buy", probability_up=.7, price=1)
        self.client.post(reverse("core:broker_delete", args=[account.pk]))
        self.assertEqual(BrokerAccount.objects.count(), 0)
        self.assertEqual((EquitySnapshot.objects.count(), Signal.objects.count()), (0, 0))

    def test_get_requests_cannot_rotate_or_delete(self):
        user = self.login()
        self.client.post(reverse("core:brokers"), FORM)
        account = BrokerAccount.objects.get(user=user)
        self.assertEqual(self.client.get(reverse("core:broker_rotate", args=[account.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("core:broker_delete", args=[account.pk])).status_code, 405)


class WarehousePageTests(TestCase):
    def setUp(self):
        Signal.objects.create(symbol="EURUSD", timeframe="H1", direction="buy", probability_up=.7, price=1.1, hit=True, outcome_return=.001)
        Signal.objects.create(symbol="GBPUSD", timeframe="H1", direction="sell", probability_up=.3, price=1.2, hit=False, outcome_return=.001)
        PriceBar.objects.create(symbol="EURUSD", timeframe="H1", time="2026-12-01T10:00:00Z", open=1, high=1, low=1, close=1)

    def as_role(self, role):
        self.client.force_login(User.objects.create_user(f"u_{role}", password="Str0ng-pass-123", role=role))

    def test_explorer_filters_by_table_and_symbol(self):
        self.as_role("regular")
        response = self.client.get(reverse("core:explorer"), {"table": "signals", "symbol": "gbpusd"})
        self.assertContains(response, "GBPUSD")
        self.assertNotContains(response, ">EURUSD<")
        self.assertContains(self.client.get(reverse("core:explorer"), {"table": "bars"}), "EURUSD")

    def test_explorer_survives_garbage_parameters(self):
        self.as_role("regular")
        self.assertEqual(self.client.get(reverse("core:explorer"), {"table": "users", "days": "x", "symbol": "<script>"}).status_code, 200)

    def test_csv_export_is_vvip_only_and_validates_the_table(self):
        self.as_role("vip")
        self.assertEqual(self.client.get(reverse("core:export_csv", args=["signals"])).status_code, 403)
        self.as_role("vvip")
        response = self.client.get(reverse("core:export_csv", args=["signals"]))
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("EURUSD", response.content.decode())
        self.assertEqual(self.client.get(reverse("core:export_csv", args=["auth_user"])).status_code, 404)

    def test_mining_page_reports_hit_rates_with_caveats(self):
        self.as_role("vip")
        response = self.client.get(reverse("core:mining"))
        self.assertContains(response, "EURUSD")
        self.assertContains(response, "Too few signals")
        self.assertContains(response, "not proof")

    def test_dashboard_renders_with_data_and_charts_payload(self):
        self.as_role("vip")
        response = self.client.get(reverse("core:dashboard"))
        self.assertContains(response, 'id="chart-data"')
        self.assertEqual(response.context["overall"]["n"], 2)
