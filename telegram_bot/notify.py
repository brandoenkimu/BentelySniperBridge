import logging

import requests
from django.conf import settings

logger = logging.getLogger(__name__)
TELEGRAM_API = "https://api.telegram.org"


def api_call(method, payload=None, timeout=10):
    """Call a Bot API method. Returns the parsed JSON, or None if no token is set or the call fails."""
    token = settings.TELEGRAM_BOT_TOKEN
    if not token:
        return None
    try:
        return requests.post(f"{TELEGRAM_API}/bot{token}/{method}", json=payload or {}, timeout=timeout).json()
    except (requests.RequestException, ValueError):
        logger.exception("Telegram %s failed", method)
        return None


def send_message(text, chat_id=None, buttons=None):
    """Send plain text. Returns True on success. Does nothing without a token and a chat."""
    target = chat_id or settings.TELEGRAM_CHAT_ID
    if not settings.TELEGRAM_BOT_TOKEN or not target:
        return False
    payload = {"chat_id": target, "text": text, "disable_web_page_preview": True}
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": buttons}
    result = api_call("sendMessage", payload)
    return bool(result and result.get("ok"))


def notify_user(user, text, kind="signal"):
    """Alert one member on their linked Telegram. Only paid members get alerts, and they can switch kinds off."""
    if not user.telegram_chat_id or not user.has_paid_access:
        return False
    if kind == "signal" and not user.notify_signals:
        return False
    if kind == "trade" and not user.notify_trades:
        return False
    from .menu import keyboard  # here to avoid an import cycle

    return send_message(text, chat_id=user.telegram_chat_id, buttons=keyboard())
