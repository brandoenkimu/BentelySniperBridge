"""The bot's brain: turns one Telegram update into a reply. Used by the webhook and by telegram_poll."""
from django.conf import settings
from django.utils import timezone

from accounts.models import User
from trading import warehouse

from . import linking, menu
from .notify import api_call, send_message

HELP = ("Commands:\n/status  latest signals\n/accounts  your connected accounts\n/plan  your plan\n/unlink  stop alerts here\n/help  this message")


def _site(path=""):
    return (settings.SITE_URL or "your website") + path


def handle_update(update):
    query = update.get("callback_query")
    if query:
        return _button_press(query)
    message = update.get("message") or {}
    chat = message.get("chat") or {}
    chat_id, text = str(chat.get("id", "")), (message.get("text") or "").strip()
    if not chat_id or chat.get("type") != "private" or not text:
        return None  # alerts and commands work in private chats only
    command, _, argument = text.partition(" ")
    command = command.split("@")[0].lower()
    username = (message.get("from") or {}).get("username", "")
    reply = _reply(command, argument.strip(), chat_id, username)
    linked = User.objects.filter(telegram_chat_id=chat_id).exists()
    send_message(reply, chat_id=chat_id, buttons=menu.keyboard() if linked and command in ("/start", "/help", "/status", "/menu") else None)
    return reply


def _button_press(query):
    chat = (query.get("message") or {}).get("chat") or {}
    chat_id, key = str(chat.get("id", "")), query.get("data", "")
    api_call("answerCallbackQuery", {"callback_query_id": query.get("id", "")})
    user = User.objects.filter(telegram_chat_id=chat_id).first()
    if not user or chat.get("type") != "private":
        return None
    if key == "plan":
        reply = _reply("/plan", "", chat_id, "")
    elif not user.has_paid_access:
        reply = f"That needs a paid plan. See plans: {_site('/pricing/')}"
    elif key == "setups":
        reply = menu.setups_text(user)
    elif key == "results":
        reply = menu.results_text(user)
    elif key == "open":
        reply = menu.open_text(user)
    elif key in menu.GROUPS:
        reply = menu.signals_text(user, key)
    else:
        return None
    send_message(reply, chat_id=chat_id, buttons=menu.keyboard())
    return reply


def _reply(command, argument, chat_id, username):
    user = User.objects.filter(telegram_chat_id=chat_id).first()
    if command == "/start" and argument.startswith("link_"):
        linked = linking.consume(argument[5:], chat_id, username)
        if linked is None:
            return f"That link has expired or was already used. Open your profile on {_site('/profile/')} and press Connect Telegram again."
        extra = "" if linked.has_paid_access else f"\n\nAlerts need a paid plan: {_site('/pricing/')}"
        return f"Connected, {linked.username}. You will get your alerts here.{extra}\n\n{HELP}"
    if user is None:
        if command in ("/start", "/help"):
            return f"Welcome to BentelySniperBridge. To get alerts, open your profile on {_site('/profile/')} and press Connect Telegram. No codes to copy."
        return f"This chat is not connected yet. Open {_site('/profile/')} and press Connect Telegram."
    if command == "/unlink":
        linking.unlink(user)
        return "Disconnected. You will not get alerts here any more."
    if command in ("/start", "/help"):
        return f"Hello {user.username}.\n\n{HELP}"
    if command == "/plan":
        subs = list(user.subscriptions.filter(expires_at__gt=timezone.now()).select_related("plan"))
        if not subs:
            if user.has_paid_access:  # level set by an administrator, without a dated subscription
                return f"You have {user.effective_role_display} access, set by the administrator."
            return f"You are on the free level. See plans: {_site('/pricing/')}"
        best = max(subs, key=lambda s: s.expires_at)
        return f"{user.effective_role_display} plan, active until {best.expires_at:%d %b %Y}."
    if not user.has_paid_access:
        return f"That needs a paid plan. See plans: {_site('/pricing/')}"
    if command == "/status":
        rows = list(warehouse.signals_for(user).exclude(direction="hold")[:5])
        if not rows:
            return "No signals yet."
        return "Latest signals (model output, not advice):\n" + "\n".join(
            f"{s.symbol} {s.timeframe} {s.direction.upper()} p_up {s.probability_up:.2f}  {s.created_at:%d %b %H:%M}" for s in rows)
    if command == "/accounts":
        rows = list(warehouse.accounts_for(user)) if not user.is_admin_role else list(user.broker_accounts.all())
        if not rows:
            return f"No broker accounts yet. Add one on {_site('/brokers/')}."
        return "\n".join(f"{a.label}: {a.status}, equity {a.equity if a.equity is not None else 'n/a'} {a.currency}" for a in rows)
    return HELP
