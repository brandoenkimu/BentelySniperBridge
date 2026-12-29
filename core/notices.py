"""What a member still needs to do, worked out live so it clears itself once done."""
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from billing.models import active_subscriptions
from trading.models import BrokerAccount

from .models import Announcement


def for_user(user):
    """(level, title, text, link) rows. level is "action" or "info"."""
    rows = []
    profile = reverse("core:profile")
    if not user.phone:
        rows.append(("action", "Add your phone number", "Needed for M-Pesa payments and account recovery.", profile))
    if not user.email:
        rows.append(("action", "Add your email", "Used for password resets.", profile))
    if not user.telegram_chat_id:
        rows.append(("action", "Connect Telegram", "Get entry and close alerts on your phone.", profile))
    if not BrokerAccount.objects.filter(user=user).exists():
        rows.append(("action", "Add a trading account", "You need its token for the agent and EA.", reverse("core:brokers")))
    soon = timezone.now() + timedelta(days=5)
    for sub in active_subscriptions(user):
        if sub.expires_at <= soon:
            rows.append(("action", "Your plan expires soon", f"It ends on {sub.expires_at:%d %b}.", reverse("billing:pricing")))
    if not user.has_paid_access:
        rows.append(("action", "No active plan", "Signals and the EA need a plan.", reverse("billing:pricing")))
    rows += [("info", a.title, a.body, "") for a in Announcement.objects.filter(active=True)[:10]]
    return rows
