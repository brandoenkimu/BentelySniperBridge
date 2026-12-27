from django.core.management import CommandError, call_command
from django.test import TestCase

from accounts.models import User
from trading.models import BrokerAccount, EquitySnapshot, PriceBar, Signal


class SeedDemoTests(TestCase):
    def test_refuses_outside_debug_without_force(self):
        with self.assertRaises(CommandError):
            call_command("seed_demo")

    def test_seed_creates_users_accounts_and_scored_signals(self):
        call_command("seed_demo", force=True)
        self.assertEqual(User.objects.filter(username__startswith="demo_").count(), 5)
        self.assertEqual(BrokerAccount.objects.count(), 4)
        self.assertGreater(EquitySnapshot.objects.count(), 100)
        self.assertGreater(PriceBar.objects.count(), 500)
        self.assertTrue(Signal.objects.filter(hit__isnull=False).exists())
        call_command("seed_demo", force=True)  # safe to run twice
        self.assertEqual(BrokerAccount.objects.count(), 4)
