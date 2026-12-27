import json
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from billing.models import Plan, grant_subscription
from core.models import ErrorLog
from trading.models import BrokerAccount, Signal

from . import linking
from .bot import handle_update
from .models import TelegramLink
from .notify import notify_user


def update(text, chat_id=111, chat_type="private", username="annie"):
    return {"message": {"chat": {"id": chat_id, "type": chat_type}, "from": {"username": username}, "text": text}}


@override_settings(TELEGRAM_BOT_USERNAME="MyBot", SITE_URL="https://site.example")
@mock.patch("telegram_bot.bot.send_message", return_value=True)
class LinkingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", password="Str0ng-pass-123")

    def make_token(self):
        token, link = linking.create_link(self.user)
        self.assertEqual(link, f"https://t.me/MyBot?start=link_{token}")
        return token

    def test_connect_button_gives_a_deep_link_and_start_links_the_chat(self, send):
        self.client.force_login(self.user)
        page = self.client.post(reverse("core:telegram_connect"))
        self.assertContains(page, "https://t.me/MyBot?start=link_")
        token = TelegramLink.objects.get().token_hash and linking.create_link(self.user)[0]
        reply = handle_update(update(f"/start link_{token}"))
        self.assertIn("Connected, ann", reply)
        self.user.refresh_from_db()
        self.assertEqual((self.user.telegram_chat_id, self.user.telegram_username), ("111", "annie"))
        self.assertIsNotNone(self.user.telegram_linked_at)

    def test_token_works_once_only(self, send):
        token = self.make_token()
        handle_update(update(f"/start link_{token}"))
        self.assertIn("expired or was already used", handle_update(update(f"/start link_{token}", chat_id=222)))

    def test_expired_and_made_up_tokens_are_rejected(self, send):
        token = self.make_token()
        TelegramLink.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertIn("expired", handle_update(update(f"/start link_{token}")))
        self.assertIn("expired", handle_update(update("/start link_notarealtoken")))
        self.user.refresh_from_db()
        self.assertEqual(self.user.telegram_chat_id, "")

    def test_tokens_are_stored_hashed(self, send):
        token = self.make_token()
        self.assertNotIn(token, TelegramLink.objects.get().token_hash)

    def test_a_chat_belongs_to_one_account(self, send):
        other = User.objects.create_user("bob", password="Str0ng-pass-123")
        handle_update(update(f"/start link_{self.make_token()}"))
        token2, _ = linking.create_link(other)
        handle_update(update(f"/start link_{token2}"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.telegram_chat_id, "")
        self.assertEqual(User.objects.get(pk=other.pk).telegram_chat_id, "111")

    def test_new_link_replaces_older_unused_ones(self, send):
        first = self.make_token()
        second = self.make_token()
        self.assertEqual(TelegramLink.objects.count(), 1)
        self.assertIn("expired", handle_update(update(f"/start link_{first}")))
        self.assertIn("Connected", handle_update(update(f"/start link_{second}")))

    @override_settings(TELEGRAM_BOT_USERNAME="", TELEGRAM_BOT_TOKEN="")
    def test_connect_explains_when_telegram_is_not_set_up(self, send):
        self.client.force_login(self.user)
        response = self.client.post(reverse("core:telegram_connect"), follow=True)
        self.assertContains(response, "not set up")


@override_settings(SITE_URL="https://site.example")
@mock.patch("telegram_bot.bot.send_message", return_value=True)
class CommandTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", password="Str0ng-pass-123", telegram_chat_id="111")

    def test_unlinked_chats_are_told_how_to_connect_and_nothing_leaks(self, send):
        stranger = handle_update(update("/status", chat_id=999))
        self.assertIn("not connected", stranger)
        self.assertIn("Connect Telegram", handle_update(update("/start", chat_id=999)))

    def test_group_chats_are_ignored(self, send):
        self.assertIsNone(handle_update(update("/status", chat_type="group")))
        send.assert_not_called()

    def test_free_users_are_pointed_to_pricing(self, send):
        self.assertIn("/pricing/", handle_update(update("/status")))
        self.assertIn("free Starter", handle_update(update("/plan")))

    def test_paid_users_get_signals_accounts_and_plan(self, send):
        grant_subscription(self.user, Plan.objects.get(code="regular"))
        Signal.objects.create(symbol="EURUSD", timeframe="H1", direction="buy", probability_up=0.66, price=1.1)
        Signal.objects.create(symbol="GBPUSD", timeframe="H1", direction="hold", probability_up=0.5, price=1.2)
        reply = handle_update(update("/status"))
        self.assertIn("EURUSD H1 BUY", reply)
        self.assertNotIn("GBPUSD", reply)  # holds are not alerts
        self.assertIn("No broker accounts", handle_update(update("/accounts")))
        BrokerAccount.objects.create(user=self.user, label="Main", broker="B", server="S", login="1234567", token_hash="x" * 64, equity=1000.0)
        self.assertIn("Main: never", handle_update(update("/accounts")))
        self.assertIn("Regular plan, active until", handle_update(update("/plan")))

    def test_one_users_data_is_never_shown_to_another(self, send):
        grant_subscription(self.user, Plan.objects.get(code="regular"))
        bob = User.objects.create_user("bob", password="x")
        acct = BrokerAccount.objects.create(user=bob, label="BobPrivate", broker="B", server="S", login="7654321", token_hash="y" * 64)
        Signal.objects.create(account=acct, symbol="SECRET", timeframe="H1", direction="buy", probability_up=0.7, price=1)
        self.assertNotIn("SECRET", handle_update(update("/status")))
        self.assertNotIn("BobPrivate", handle_update(update("/accounts")))

    def test_unlink_command_and_view(self, send):
        self.assertIn("Disconnected", handle_update(update("/unlink")))
        self.user.refresh_from_db()
        self.assertEqual(self.user.telegram_chat_id, "")
        self.user.telegram_chat_id = "111"
        self.user.save()
        self.client.force_login(self.user)
        self.client.post(reverse("core:telegram_unlink"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.telegram_chat_id, "")


class WebhookTests(TestCase):
    def post(self, body, **extra):
        return self.client.post(reverse("telegram_bot:webhook"), json.dumps(body) if not isinstance(body, str) else body, content_type="application/json", **extra)

    @mock.patch("telegram_bot.views.handle_update")
    def test_update_is_handed_to_the_bot(self, handler):
        self.assertEqual(self.post(update("/start")).status_code, 200)
        handler.assert_called_once()

    @override_settings(TELEGRAM_WEBHOOK_SECRET="s3cret")
    @mock.patch("telegram_bot.views.handle_update")
    def test_secret_header_is_required_when_configured(self, handler):
        self.assertEqual(self.post(update("/start")).status_code, 403)
        self.assertEqual(self.post(update("/start"), HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="s3cret").status_code, 200)
        handler.assert_called_once()

    def test_bad_json_is_a_400(self):
        self.assertEqual(self.post("{nope").status_code, 400)

    @mock.patch("telegram_bot.views.handle_update", side_effect=RuntimeError("boom"))
    def test_bot_errors_are_tracked_and_telegram_still_gets_200(self, _h):
        self.assertEqual(self.post(update("/start")).status_code, 200)
        self.assertTrue(ErrorLog.objects.filter(source="telegram", exception_type="RuntimeError").exists())


class NotifyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", password="x", telegram_chat_id="111")

    @mock.patch("telegram_bot.notify.send_message", return_value=True)
    def test_only_paid_linked_users_with_the_preference_get_alerts(self, send):
        self.assertFalse(notify_user(self.user, "hi", "signal"))  # free plan
        grant_subscription(self.user, Plan.objects.get(code="regular"))
        self.user.refresh_from_db()
        self.assertTrue(notify_user(self.user, "hi", "signal"))
        self.user.notify_signals = False
        self.assertFalse(notify_user(self.user, "hi", "signal"))
        self.assertTrue(notify_user(self.user, "paid", "billing"))  # billing notices ignore the toggles
        self.user.telegram_chat_id = ""
        self.assertFalse(notify_user(self.user, "hi", "billing"))
