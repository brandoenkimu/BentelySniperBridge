import logging

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.errors import record_error

from .models import Payment, grant_subscription

logger = logging.getLogger(__name__)
CANCELLED_CODES = {1032}  # request cancelled by the user


def callback_url(request):
    base = settings.SITE_URL or request.build_absolute_uri("/").rstrip("/")
    return f"{base}/billing/mpesa/callback/{settings.MPESA_CALLBACK_SECRET}/"


@transaction.atomic
def apply_result(payment, code, desc="", receipt="", amount=None, raw=None):
    """Settle a pending payment exactly once, from the callback or from a status query."""
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status != Payment.Status.PENDING:
        return payment  # already settled: callbacks can arrive twice
    payment.result_code, payment.result_desc, payment.raw_callback = code, (desc or "")[:255], raw
    if code == 0:
        if amount is not None and int(float(amount)) != payment.amount:
            payment.status = Payment.Status.FAILED
            payment.result_desc = f"Amount mismatch: expected {payment.amount}, got {amount}"
            record_error("payment", payment.result_desc)
        else:
            payment.status, payment.paid_at, payment.mpesa_receipt = Payment.Status.SUCCESS, timezone.now(), (receipt or "")[:32]
            payment.save()
            grant_subscription(payment.user, payment.plan, payment=payment)
            transaction.on_commit(lambda: _tell_user(payment))
            return payment
    elif code in CANCELLED_CODES:
        payment.status = Payment.Status.CANCELLED
    else:
        payment.status = Payment.Status.FAILED
    payment.save()
    return payment


def _tell_user(payment):
    try:
        from telegram_bot.notify import notify_user

        notify_user(payment.user, f"Payment received. Your {payment.plan.name} plan is active. Receipt {payment.mpesa_receipt or 'n/a'}.", "billing")
    except Exception:  # noqa: BLE001
        logger.exception("payment notification failed")
