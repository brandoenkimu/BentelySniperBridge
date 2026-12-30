from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from telegram_bot.bot import handle_update
from telegram_bot.notify import api_call


class Command(BaseCommand):
    help = "Run the bot on your own PC without a public website (long polling). For local testing only."

    def handle(self, *args, **options):
        if not settings.TELEGRAM_BOT_TOKEN:
            raise CommandError("Set TELEGRAM_BOT_TOKEN in .env first.")
        api_call("deleteWebhook")  # polling and a webhook cannot be used together
        self.stdout.write("Bot is listening. Press Ctrl+C to stop.")
        offset = None
        try:
            while True:
                result = api_call("getUpdates", {"timeout": 25, "offset": offset, "allowed_updates": ["message", "callback_query"]}, timeout=40)
                for update in (result or {}).get("result", []):
                    offset = update["update_id"] + 1
                    reply = handle_update(update)
                    if reply:
                        self.stdout.write(f"replied: {reply[:60]}")
        except KeyboardInterrupt:
            self.stdout.write("Stopped.")
