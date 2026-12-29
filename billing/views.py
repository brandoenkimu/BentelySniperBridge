import hmac
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from accounts.permissions import ROLE_RANK, user_rank
from core.errors import record_error

from . import crypto, mpesa
from .models import CryptoOrder, Payment, Plan, active_subscriptions
from .services import apply_result, callback_url

STATUS_TEXT = {
    "pending": "Check your phone and enter your M-Pesa PIN.",
    "success": "Payment received. Your plan is active.",
    "failed": "The payment did not go through.",
    "cancelled": "You cancelled the payment on your phone.",
}


def payments_enabled():
    return mpesa.is_configured() and bool(settings.MPESA_CALLBACK_SECRET)


def missing_settings():
    """Names (never values) of payment settings the running site cannot see."""
    names = ("MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_CALLBACK_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY")
    return [n for n in names if not getattr(settings, n, "")]


def pricing(request):
    rank = user_rank(request.user) if request.user.is_authenticated else 0
    plans = [dict(plan=p, owned=rank >= ROLE_RANK[p.role]) for p in Plan.objects.filter(is_active=True)]
    return render(request, "billing/pricing.html", {"plans": plans, "payments_enabled": payments_enabled(),
                                                    "missing": missing_settings(),
                                                    "crypto_enabled": crypto.is_configured(),
                                                    "mpesa_number": not request.user.is_authenticated or not request.user.phone
                                                    or request.user.phone.startswith("254")})


@login_required
def billing_home(request):
    return render(request, "billing/billing.html", {
        "subscriptions": active_subscriptions(request.user),
        "crypto_orders": CryptoOrder.objects.filter(user=request.user).select_related("plan")[:10],
        "payments": Payment.objects.filter(user=request.user).select_related("plan")[:20],
    })


@login_required
@require_POST
def checkout(request, code):
    plan = get_object_or_404(Plan, code=code, is_active=True)
    if not payments_enabled():
        messages.error(request, "Payments are not switched on yet. Please contact an administrator.")
        return redirect("billing:pricing")
    try:
        phone = mpesa.normalize_msisdn(request.user.phone or request.POST.get("phone"))
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("billing:pricing")
    recent = Payment.objects.filter(user=request.user, plan=plan, status=Payment.Status.PENDING,
                                    created_at__gte=timezone.now() - timezone.timedelta(seconds=10)).first()
    if recent:  # a prompt is already on the phone: do not send a second one
        return redirect("billing:pay", pk=recent.pk)
    payment = Payment.objects.create(user=request.user, plan=plan, amount=plan.price_kes, phone=phone)
    try:
        data = mpesa.stk_push(phone, plan.price_kes, f"BSB{payment.pk}", "Subscription", callback_url(request))
    except mpesa.MpesaError as exc:
        payment.status, payment.result_desc = Payment.Status.FAILED, str(exc)[:255]
        payment.save()
        record_error("payment", f"STK push failed: {exc}", request=request)
        messages.error(request, f"We could not send the M-Pesa prompt: {exc}")
        return redirect("billing:pricing")
    payment.merchant_request_id = data.get("MerchantRequestID", "")
    payment.checkout_request_id = data.get("CheckoutRequestID", "")
    payment.save()
    if not request.user.phone:
        request.user.phone = phone
        request.user.save(update_fields=["phone"])
    return redirect("billing:pay", pk=payment.pk)


@login_required
def pay(request, pk):
    payment = get_object_or_404(Payment, pk=pk, user=request.user)
    return render(request, "billing/pay.html", {"payment": payment})


@login_required
def pay_status(request, pk):
    """Polled by the payment page. Falls back to asking Safaricom when the callback has not arrived."""
    payment = get_object_or_404(Payment, pk=pk, user=request.user)
    if payment.status == Payment.Status.PENDING and payment.checkout_request_id:
        now = timezone.now()
        age = (now - payment.created_at).total_seconds()
        due = age > 12 and (payment.checked_at is None or (now - payment.checked_at).total_seconds() > 8)
        if due:
            payment.checked_at = now
            payment.save(update_fields=["checked_at"])
            try:
                data = mpesa.stk_query(payment.checkout_request_id)
                if data.get("ResultCode") not in (None, ""):
                    apply_result(payment, int(data["ResultCode"]), data.get("ResultDesc", ""), raw=data)
            except (mpesa.MpesaError, ValueError, TypeError):
                pass
        if age > 300:
            apply_result(payment, 1037, "Timed out waiting for the M-Pesa prompt")
        payment.refresh_from_db()
    return JsonResponse({"status": payment.status, "message": STATUS_TEXT.get(payment.status, ""),
                         "detail": payment.result_desc if payment.status in ("failed",) else "",
                         "receipt": payment.mpesa_receipt})


@csrf_exempt
@require_POST
def mpesa_callback(request, secret):
    """Safaricom posts the result here. The secret in the URL is the only credential, so keep it private."""
    expected = settings.MPESA_CALLBACK_SECRET
    if not expected or not hmac.compare_digest(secret, expected):
        return HttpResponseForbidden()
    allowed = settings.MPESA_CALLBACK_IPS
    if allowed:
        ip = (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR", ""))
        if ip not in allowed:
            return HttpResponseForbidden()
    try:
        callback = json.loads(request.body)["Body"]["stkCallback"]
        items = {i["Name"]: i.get("Value") for i in (callback.get("CallbackMetadata") or {}).get("Item", [])}
        payment = Payment.objects.filter(checkout_request_id=callback.get("CheckoutRequestID", "")).first()
        if payment:
            apply_result(payment, int(callback.get("ResultCode", 1)), callback.get("ResultDesc", ""),
                         receipt=str(items.get("MpesaReceiptNumber", "")), amount=items.get("Amount"), raw=callback)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        record_error("payment", f"Unreadable M-Pesa callback: {exc}")
    return JsonResponse({"ResultCode": 0, "ResultDesc": "Accepted"})  # always acknowledge


@login_required
@require_POST
def crypto_checkout(request, code):
    plan = get_object_or_404(Plan, code=code, is_active=True)
    if not crypto.is_configured():
        messages.error(request, "USDT payments are not available yet. Please use M-Pesa or contact us.")
        return redirect("billing:pricing")
    return redirect("billing:crypto_pay", pk=crypto.new_order(request.user, plan).pk)


@login_required
def crypto_pay(request, pk):
    order = get_object_or_404(CryptoOrder, pk=pk, user=request.user)
    now = timezone.now()
    if order.status == "pending" and (not order.checked_at or (now - order.checked_at).total_seconds() > 20):
        CryptoOrder.objects.filter(pk=order.pk).update(checked_at=now)
        try:
            order = crypto.check(order)
        except Exception as exc:  # noqa: BLE001  (network trouble: the page simply tries again)
            record_error("payment", f"Crypto check failed: {exc}", request=request)
    return render(request, "billing/crypto.html", {"order": order})
