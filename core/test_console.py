from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from trading.models import WatchedSymbol


class ConsoleTests(TestCase):
    def test_admin_only_and_all_tabs_work(self):
        self.client.force_login(User.objects.create_user("member", password="pw-123456789"))
        self.assertNotEqual(self.client.get(reverse("core:console")).status_code, 200)
        self.client.force_login(User.objects.create_superuser("boss", "b@x.com", "pw-123456789"))
        for tab in ("overview", "trades", "signals", "symbols", "users"):
            self.assertEqual(self.client.get(reverse("core:console_tab", args=[tab])).status_code, 200)
        self.client.post(reverse("core:symbol_save"), {"action": "add", "symbol": "XAUUSDb", "timeframe": "M5", "model": "gbm"})
        self.assertTrue(WatchedSymbol.objects.get(symbol="XAUUSDb").enabled)
