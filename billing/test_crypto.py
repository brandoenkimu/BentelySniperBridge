from unittest import mock

from django.test import TestCase, override_settings

from accounts import phones
from accounts.models import User

from . import crypto
from .models import Plan, best_active_role

WALLET = "TTestWalletAddress111111111111111111"


@override_settings(USDT_TRC20_ADDRESS=WALLET, USDT_KES_RATE="130")
class CryptoTests(TestCase):
    def test_only_the_exact_amount_activates_the_plan_once(self):
        user = User.objects.create_user("c1", password="pw-123456789")
        plan = Plan.objects.create(code="t-c", name="T", role="vip", price_kes=1300)
        order = crypto.new_order(user, plan)
        row = {"to": WALLET, "type": "Transfer", "token_info": {"address": crypto.USDT_CONTRACT}, "transaction_id": "abc",
               "from": "Tpayer", "block_timestamp": int(order.created_at.timestamp() * 1000) + 1000, "value": "10000000"}
        with mock.patch.object(crypto, "transfers", return_value=[row]):
            self.assertEqual(crypto.check(order).status, "pending")
        row["value"] = str(int(order.amount * 1_000_000))
        with mock.patch.object(crypto, "transfers", return_value=[row]):
            self.assertEqual(crypto.check(order).status, "paid")
        self.assertEqual(best_active_role(user), "vip")

    def test_international_numbers(self):
        self.assertEqual(phones.normalize("0712345678", "KE"), "254712345678")
        self.assertEqual(phones.normalize("2025550123", "US"), "12025550123")
        with self.assertRaises(ValueError):
            phones.normalize("123", "KE")
