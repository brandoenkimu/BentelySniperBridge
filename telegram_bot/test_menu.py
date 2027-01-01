from unittest import mock

from django.test import TestCase

from accounts.models import User

from . import bot, menu


class MenuTests(TestCase):
    def test_coloured_buttons_and_button_press(self):
        self.assertEqual({b["style"] for row in menu.keyboard() for b in row}, {"primary", "success", "danger"})
        User.objects.create_superuser("tg", "t@x.com", "pw-123456789", telegram_chat_id="55")
        query = {"callback_query": {"id": "1", "data": "swing", "message": {"chat": {"id": 55, "type": "private"}}}}
        with mock.patch.object(bot, "send_message") as send, mock.patch.object(bot, "api_call"):
            bot.handle_update(query)
        self.assertIn("swing", send.call_args.args[0].lower())
        self.assertIn("No setups yet", menu.setups_text(User.objects.get(username="tg")))
        self.assertIn("No closed trades", menu.results_text(User.objects.get(username="tg")))

    def test_plan_set_by_admin_is_not_free(self):
        User.objects.create_user("adm-set", password="pw-123456789", role="vvip", telegram_chat_id="77")
        self.assertNotIn("free level", bot._reply("/plan", "", "77", ""))
