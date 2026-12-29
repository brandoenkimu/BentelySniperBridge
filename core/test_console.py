from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from billing.models import Plan, best_active_role
from trading.models import WatchedSymbol


class ConsoleTests(TestCase):
    def test_admin_only_and_all_tabs_work(self):
        self.client.force_login(User.objects.create_user("member", password="pw-123456789"))
        self.assertNotEqual(self.client.get(reverse("core:console")).status_code, 200)
        self.client.force_login(User.objects.create_superuser("boss", "b@x.com", "pw-123456789"))
        for tab in ("overview", "trades", "signals", "symbols", "users", "plans"):
            self.assertEqual(self.client.get(reverse("core:console_tab", args=[tab])).status_code, 200)
        self.client.post(reverse("core:symbol_save"), {"action": "add", "symbol": "XAUUSDb", "timeframe": "M5", "model": "gbm"})
        self.assertTrue(WatchedSymbol.objects.get(symbol="XAUUSDb").enabled)

    def test_admin_grants_a_plan_that_is_active_at_once(self):
        boss = User.objects.create_superuser("boss2", "c@x.com", "pw-123456789")
        member = User.objects.create_user("m2", password="pw-123456789")
        plan = Plan.objects.create(code="t-vip", name="Test VIP", role="vip", price_kes=100)
        self.client.force_login(boss)
        self.client.post(reverse("core:plan_assign"), {"user": member.pk, "plan": plan.pk, "action": "grant"})
        self.assertEqual(best_active_role(member), "vip")
        self.client.post(reverse("core:plan_assign"), {"user": member.pk, "action": "end"})
        self.assertIsNone(best_active_role(member))
