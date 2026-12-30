from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from telegram_bot.notify import api_call

COMMANDS = [("status", "Latest signals"), ("accounts", "Your connected accounts"), ("plan", "Your plan"),
            ("unlink", "Stop alerts in this chat"), ("help", "What I can do")]


class Command(BaseCommand):
    help = "Connect the bot to your live website (webhook) and set its menu. Run once after deploying."

    def add_arguments(self, parser):
        parser.add_argument("--site-url", default=settings.SITE_URL, help="Public https address of the site")
        parser.add_argument("--delete", action="store_true", help="Remove the webhook instead")

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("Set TELEGRAM_BOT_TOKEN in .env first.")
        me = api_call("getMe")
        if not me or not me.get("ok"):
            raise CommandError("Telegram rejected the token. Check TELEGRAM_BOT_TOKEN.")
        self.stdout.write(f"Bot: @{me['result']['username']}")
        if options["delete"]:
            self.stdout.write(str(api_call("deleteWebhook")))
            return
        site = (options["site_url"] or "").rstrip("/")
        if not site.startswith("https://"):
            raise CommandError("Telegram needs a public https address. Pass --site-url https://yourdomain.com (or set SITE_URL).")
        payload = {"url": f"{site}/telegram/webhook/", "allowed_updates": ["message", "callback_query"]}
        if settings.TELEGRAM_WEBHOOK_SECRET:
            payload["secret_token"] = settings.TELEGRAM_WEBHOOK_SECRET
        self.stdout.write(f"setWebhook: {api_call('setWebhook', payload)}")
        api_call("setMyCommands", {"commands": [{"command": c, "description": d} for c, d in COMMANDS]})
        info = (api_call("getWebhookInfo") or {}).get("result", {})
        self.stdout.write(f"Webhook is {info.get('url')}  pending={info.get('pending_update_count')}  last_error={info.get('last_error_message')}")
