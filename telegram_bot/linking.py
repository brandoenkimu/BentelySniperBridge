import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from accounts.models import User

from .models import TelegramLink
from .notify import api_call

LINK_MINUTES = 15
_username_cache = {"value": ""}


def _hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def bot_username():
    if settings.TELEGRAM_BOT_USERNAME:
        return settings.TELEGRAM_BOT_USERNAME
    if not _username_cache["value"]:
        result = api_call("getMe")
        if result and result.get("ok"):
            _username_cache["value"] = result["result"].get("username", "")
    return _username_cache["value"]


def create_link(user):
    """Return (token, deep_link). The deep link opens Telegram and pre-fills /start with the token."""
    TelegramLink.objects.filter(user=user, used_at__isnull=True).delete()
    token = secrets.token_urlsafe(16)
    TelegramLink.objects.create(user=user, token_hash=_hash(token), expires_at=timezone.now() + timedelta(minutes=LINK_MINUTES))
    name = bot_username()
    return token, (f"https://t.me/{name}?start=link_{token}" if name else "")


def consume(token, chat_id, username=""):
    """Bind the Telegram chat to the user who made the token. Returns the user, or None if the token is bad."""
    link = TelegramLink.objects.filter(token_hash=_hash(token), used_at__isnull=True, expires_at__gt=timezone.now()).select_related("user").first()
    if link is None:
        return None
    User.objects.filter(telegram_chat_id=chat_id).exclude(pk=link.user_id).update(telegram_chat_id="", telegram_username="", telegram_linked_at=None)
    user = link.user
    user.telegram_chat_id, user.telegram_username, user.telegram_linked_at = chat_id, username[:64], timezone.now()
    user.save(update_fields=["telegram_chat_id", "telegram_username", "telegram_linked_at"])
    link.used_at = timezone.now()
    link.save(update_fields=["used_at"])
    return user


def unlink(user):
    user.telegram_chat_id, user.telegram_username, user.telegram_linked_at = "", "", None
    user.save(update_fields=["telegram_chat_id", "telegram_username", "telegram_linked_at"])
