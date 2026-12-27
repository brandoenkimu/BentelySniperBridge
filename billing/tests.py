import base64
import json
from datetime import timedelta
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from core.models import ErrorLog

from . import mpesa
from .models import Payment, Plan, Subscription, grant_subscription

PAY = dict(MPESA_CONSUMER_KEY="key", MPESA_CONSUMER_SECRET="secret", MPESA_CALLBACK_SECRET="cbsecret", MPESA_ENV="sandbox",
           MPESA_SHORTCODE="", MPESA_PASSKEY="", MPESA_CALLBACK_IPS=[])


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data

    def raise_for_status(self):
        pass


class MsisdnTests(SimpleTestCase):
    def test_accepts_common_kenyan_formats(self):
        for raw in ("0712345678", "+254712345678", "254712345678", "712345678", "0112345678", " 0712 345 678 "):
            self.assertRegex(mpesa.normalize_msisdn(raw), r"^254[17]\d{8}$", raw)

    def test_rejects_everything_else(self):
        for raw in ("", "12345", "0812345678", "+14155550123", "07123456789", "abc"):
            with self.assertRaises(ValueError, msg=raw):
                mpesa.normalize_msisdn(raw)


@override_settings(**PAY)
class DarajaClientTests(SimpleTestCase):
    @mock.patch("billing.mpesa.access_token", return_value="tok")
    @mock.patch("billing.mpesa.requests.post")
    def test_stk_push_payload_follows_the_daraja_spec(self, post, _t):
        post.return_value = FakeResponse({"ResponseCode": "0", "CheckoutRequestID": "ws_CO_1", "MerchantRequestID": "m1"})
        out = mpesa.stk_push("254712345678", 500, "BSB123456789012345", "Subscription plan", "https://x.example/cb/")
        self.assertEqual(out["CheckoutRequestID"], "ws_CO_1")
        url = post.call_args.args[0]
        body = post.call_args.kwargs["json"]
        self.assertTrue(url.startswith("https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"))
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer tok")
        self.assertEqual((body["BusinessShortCode"], body["PartyB"], body["Amount"]), ("174379", "174379", 500))
        self.assertEqual((body["PartyA"], body["PhoneNumber"], body["TransactionType"]), ("254712345678", "254712345678", "CustomerPayBillOnline"))
        self.assertEqual(len(body["Timestamp"]), 14)
        self.assertEqual(base64.b64decode(body["Password"]).decode(), "174379" + mpesa.SANDBOX_PASSKEY + body["Timestamp"])
        self.assertLessEqual(len(body["AccountReference"]), 12)
        self.assertLessEqual(len(body["TransactionDesc"]), 13)
        self.assertEqual(body["CallBackURL"], "https://x.example/cb/")

    @mock.patch("billing.mpesa.access_token", return_value="tok")
    @mock.patch("billing.mpesa.requests.post", return_value=FakeResponse({"errorMessage": "Bad Request - Invalid PhoneNumber"}))
    def test_rejection_becomes_an_error(self, _p, _t):
        with self.assertRaises(mpesa.MpesaError):
            mpesa.stk_push("254712345678", 500, "BSB1", "Plan", "https://x/cb/")

    @override_settings(MPESA_ENV="production", MPESA_SHORTCODE="", MPESA_PASSKEY="")
    def test_production_needs_its_own_shortcode_and_passkey(self):
        with self.assertRaises(mpesa.MpesaError):
            mpesa.shortcode_and_passkey()

    @mock.patch("billing.mpesa.access_token", return_value="tok")
    @mock.patch("billing.mpesa.requests.post", return_value=FakeResponse({"ResultCode": "0", "ResultDesc": "ok"}))
    def test_status_query_uses_the_checkout_id(self, post, _t):
        mpesa.stk_query("ws_CO_9")
        self.assertIn("stkpushquery", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["json"]["CheckoutRequestID"], "ws_CO_9")


def callback_body(checkout_id, code=0, amount=500, receipt="QGR7XYZ123"):
    cb = {"MerchantRequestID": "m1", "CheckoutRequestID": checkout_id, "ResultCode": code, "ResultDesc": "The service request is processed successfully." if code == 0 else "Request cancelled by user"}
    if code == 0:
        cb["CallbackMetadata"] = {"Item": [{"Name": "Amount", "Value": amount}, {"Name": "MpesaReceiptNumber", "Value": receipt}, {"Name": "PhoneNumber", "Value": 254712345678}]}
    return json.dumps({"Body": {"stkCallback": cb}})


@override_settings(**PAY)
class PaymentFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", password="Str0ng-pass-123")
        self.client.force_login(self.user)
        self.plan = Plan.objects.get(code="vip")

    def start(self, phone="0712345678", code="vip"):
        with mock.patch("billing.views.mpesa.stk_push", return_value={"MerchantRequestID": "m1", "CheckoutRequestID": "ws_CO_1", "ResponseCode": "0"}) as push:
            response = self.client.post(reverse("billing:checkout", args=[code]), {"phone": phone})
        return response, push

    def callback(self, body, secret="cbsecret", **extra):
        return self.client.post(reverse("billing:callback", args=[secret]), body, content_type="application/json", **extra)

    def test_plans_are_seeded(self):
        self.assertEqual(list(Plan.objects.values_list("code", flat=True)), ["regular", "vip", "vvip"])

    def test_checkout_creates_a_pending_payment_and_sends_one_prompt(self):
        response, push = self.start()
        payment = Payment.objects.get()
        self.assertRedirects(response, reverse("billing:pay", args=[payment.pk]))
        self.assertEqual((payment.status, payment.amount, payment.phone, payment.checkout_request_id), ("pending", 1500, "254712345678", "ws_CO_1"))
        self.assertEqual(push.call_args.args[:2], ("254712345678", 1500))
        self.assertTrue(push.call_args.args[4].endswith("/billing/mpesa/callback/cbsecret/"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone, "254712345678")
        again, push2 = self.start()
        self.assertEqual(Payment.objects.count(), 1)  # no second prompt on a double click
        push2.assert_not_called()

    def test_bad_phone_number_makes_no_payment(self):
        response, push = self.start(phone="12345")
        self.assertRedirects(response, reverse("billing:pricing"))
        self.assertEqual(Payment.objects.count(), 0)
        push.assert_not_called()

    @override_settings(MPESA_CONSUMER_KEY="")
    def test_checkout_is_refused_when_payments_are_off(self):
        response, push = self.start()
        self.assertEqual(Payment.objects.count(), 0)
        push.assert_not_called()

    def test_daraja_failure_is_recorded_and_shown_kindly(self):
        with mock.patch("billing.views.mpesa.stk_push", side_effect=mpesa.MpesaError("Invalid PhoneNumber")):
            response = self.client.post(reverse("billing:checkout", args=["vip"]), {"phone": "0712345678"}, follow=True)
        self.assertContains(response, "Invalid PhoneNumber")
        self.assertEqual(Payment.objects.get().status, "failed")
        self.assertTrue(ErrorLog.objects.filter(source="payment").exists())

    def test_successful_callback_grants_the_plan_once(self):
        self.start()
        anonymous = self.client.__class__()
        for _ in range(2):  # Safaricom may deliver twice
            self.assertEqual(anonymous.post(reverse("billing:callback", args=["cbsecret"]), callback_body("ws_CO_1", amount=1500), content_type="application/json").json()["ResultCode"], 0)
        payment = Payment.objects.get()
        self.assertEqual((payment.status, payment.mpesa_receipt), ("success", "QGR7XYZ123"))
        self.assertEqual(Subscription.objects.count(), 1)
        fresh = User.objects.get(pk=self.user.pk)
        self.assertEqual(fresh.effective_role, "vip")
        self.assertAlmostEqual((Subscription.objects.get().expires_at - timezone.now()).days, 29, delta=1)

    def test_cancelled_and_failed_payments_grant_nothing(self):
        self.start()
        self.callback(callback_body("ws_CO_1", code=1032))
        self.assertEqual(Payment.objects.get().status, "cancelled")
        Payment.objects.all().delete()
        self.start()
        self.callback(callback_body("ws_CO_1", code=1))
        self.assertEqual(Payment.objects.get().status, "failed")
        self.assertEqual(Subscription.objects.count(), 0)

    def test_amount_mismatch_is_rejected_and_flagged(self):
        self.start()
        self.callback(callback_body("ws_CO_1", amount=1))
        self.assertEqual(Payment.objects.get().status, "failed")
        self.assertEqual(Subscription.objects.count(), 0)
        self.assertTrue(ErrorLog.objects.filter(source="payment", message__contains="Amount mismatch").exists())

    def test_callback_secret_and_ip_allow_list(self):
        self.start()
        self.assertEqual(self.callback(callback_body("ws_CO_1", amount=1500), secret="wrong").status_code, 403)
        self.assertEqual(Payment.objects.get().status, "pending")
        with override_settings(MPESA_CALLBACK_IPS=["196.201.214.200"]):
            self.assertEqual(self.callback(callback_body("ws_CO_1", amount=1500), REMOTE_ADDR="10.0.0.1").status_code, 403)
            self.assertEqual(self.callback(callback_body("ws_CO_1", amount=1500), REMOTE_ADDR="196.201.214.200").status_code, 200)
        self.assertEqual(Payment.objects.get().status, "success")

    @override_settings(MPESA_CALLBACK_SECRET="")
    def test_callback_is_closed_when_no_secret_is_configured(self):
        self.assertEqual(self.callback("{}", secret="anything").status_code, 403)

    def test_garbage_and_unknown_callbacks_never_crash(self):
        self.assertEqual(self.callback("not json").status_code, 200)
        self.assertEqual(self.callback(callback_body("unknown-id")).status_code, 200)
        self.assertTrue(ErrorLog.objects.filter(source="payment", message__contains="Unreadable").exists())

    def test_status_polling_settles_a_payment_when_the_callback_never_arrives(self):
        self.start()
        payment = Payment.objects.get()
        Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now() - timedelta(seconds=30))
        url = reverse("billing:pay_status", args=[payment.pk])
        with mock.patch("billing.views.mpesa.stk_query", return_value={"errorCode": "500.001.1001", "errorMessage": "being processed"}):
            self.assertEqual(self.client.get(url).json()["status"], "pending")
        Payment.objects.filter(pk=payment.pk).update(checked_at=None)
        with mock.patch("billing.views.mpesa.stk_query", return_value={"ResultCode": "0", "ResultDesc": "ok"}):
            self.assertEqual(self.client.get(url).json()["status"], "success")
        self.assertEqual(User.objects.get(pk=self.user.pk).effective_role, "vip")

    def test_old_pending_payments_time_out(self):
        self.start()
        payment = Payment.objects.get()
        Payment.objects.filter(pk=payment.pk).update(created_at=timezone.now() - timedelta(minutes=10))
        with mock.patch("billing.views.mpesa.stk_query", return_value={}):
            self.assertEqual(self.client.get(reverse("billing:pay_status", args=[payment.pk])).json()["status"], "failed")

    def test_other_users_cannot_see_my_payment(self):
        self.start()
        payment = Payment.objects.get()
        self.client.force_login(User.objects.create_user("eve", password="Str0ng-pass-123"))
        self.assertEqual(self.client.get(reverse("billing:pay", args=[payment.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("billing:pay_status", args=[payment.pk])).status_code, 404)

    def test_renewing_extends_and_upgrading_raises_the_level(self):
        first = grant_subscription(self.user, Plan.objects.get(code="regular"))
        second = grant_subscription(self.user, Plan.objects.get(code="regular"))
        self.assertAlmostEqual((second.expires_at - first.expires_at).days, 30, delta=1)
        grant_subscription(self.user, Plan.objects.get(code="vvip"))
        self.assertEqual(User.objects.get(pk=self.user.pk).effective_role, "vvip")

    def test_pages_render(self):
        self.assertContains(self.client.get(reverse("billing:pricing")), "Pay KES 1500 with M-Pesa")
        self.assertEqual(self.client.get(reverse("billing:home")).status_code, 200)
        grant_subscription(self.user, self.plan)
        page = self.client.get(reverse("billing:pricing"))
        self.assertContains(page, "You have this level")
        self.assertContains(self.client.get(reverse("billing:home")), "VIP")

    def test_guest_sees_signup_buttons_and_payments_off_banner(self):
        self.client.logout()
        self.assertContains(self.client.get(reverse("billing:pricing")), "Sign up to subscribe")
        with override_settings(MPESA_CONSUMER_KEY=""):
            self.assertContains(self.client.get(reverse("billing:pricing")), "Online payments are being set up")
