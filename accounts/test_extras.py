from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from billing.models import Plan, Subscription, grant_subscription

from .google import GoogleAuthError
from .models import User

CLAIMS = {"sub": "g-123", "email": "Ann@Example.com", "email_verified": True, "given_name": "Ann", "family_name": "Mwangi", "iss": "accounts.google.com"}


def post_google(client, body=None):
    return client.post(reverse("accounts:google"), body or {"credential": "tok"}, content_type="application/json")


class EffectiveRoleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", password="Str0ng-pass-123")

    def sub(self, code, days):
        plan = Plan.objects.get(code=code)
        now = timezone.now()
        return Subscription.objects.create(user=self.user, plan=plan, starts_at=now - timedelta(days=1) if days > 0 else now - timedelta(days=40),
                                           expires_at=now + timedelta(days=days) if days > 0 else now - timedelta(days=10))

    def test_free_user_has_no_paid_access(self):
        self.assertEqual(self.user.effective_role, "starter")
        self.assertFalse(self.user.has_paid_access)

    def test_active_plan_raises_the_level(self):
        self.sub("vip", 10)
        fresh = User.objects.get(pk=self.user.pk)
        self.assertEqual(fresh.effective_role, "vip")
        self.assertTrue(fresh.has_paid_access and fresh.is_vip_or_above and not fresh.is_vvip_or_above)

    def test_expired_plan_gives_nothing(self):
        self.sub("vvip", 0)
        self.assertEqual(User.objects.get(pk=self.user.pk).effective_role, "starter")

    def test_highest_of_admin_granted_and_paid_wins(self):
        self.user.role = "vip"
        self.user.save()
        self.sub("regular", 10)
        self.assertEqual(User.objects.get(pk=self.user.pk).effective_role, "vip")
        self.sub("vvip", 10)
        self.assertEqual(User.objects.get(pk=self.user.pk).effective_role, "vvip")

    def test_superuser_is_always_admin_and_refresh_clears_the_cache(self):
        self.assertEqual(self.user.effective_role, "starter")
        grant_subscription(self.user, Plan.objects.get(code="regular"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.effective_role, "regular")
        root = User.objects.create_superuser("root", "r@example.com", "Str0ng-pass-123")
        self.assertEqual(root.effective_role, "admin")

    def test_pages_follow_the_paid_level(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("core:warehouse")).status_code, 403)
        grant_subscription(self.user, Plan.objects.get(code="regular"))
        self.assertEqual(self.client.get(reverse("core:warehouse")).status_code, 200)
        self.assertEqual(self.client.get(reverse("core:mining")).status_code, 403)


@override_settings(GOOGLE_CLIENT_ID="test-client")
class GoogleSignInTests(TestCase):
    @mock.patch("accounts.views.verify_credential", return_value=CLAIMS)
    def test_new_google_user_is_created_and_signed_in(self, _v):
        response = post_google(self.client)
        self.assertEqual(response.json(), {"ok": True, "redirect": reverse("core:dashboard")})
        user = User.objects.get(google_sub="g-123")
        self.assertEqual((user.email, user.first_name, user.last_name, user.role), ("ann@example.com", "Ann", "Mwangi", "starter"))
        self.assertFalse(user.has_usable_password())
        self.assertTrue(user.accepted_terms)
        self.assertEqual(self.client.get(reverse("core:dashboard")).status_code, 200)

    @mock.patch("accounts.views.verify_credential", return_value=CLAIMS)
    def test_second_sign_in_reuses_the_same_user(self, _v):
        post_google(self.client)
        self.client.logout()
        post_google(self.client)
        self.assertEqual(User.objects.count(), 1)

    @mock.patch("accounts.views.verify_credential", return_value=dict(CLAIMS, email_verified=False))
    def test_unverified_google_email_is_rejected(self, _v):
        self.assertEqual(post_google(self.client).status_code, 400)
        self.assertEqual(User.objects.count(), 0)

    @mock.patch("accounts.views.verify_credential", return_value=CLAIMS)
    def test_existing_password_account_is_not_taken_over_by_email(self, _v):
        victim = User.objects.create_user("ann", email="ann@example.com", password="Str0ng-pass-123")
        response = post_google(self.client)
        self.assertEqual(response.status_code, 400)
        self.assertIn("Sign in with your password", response.json()["error"])
        victim.refresh_from_db()
        self.assertIsNone(victim.google_sub)

    @mock.patch("accounts.views.verify_credential", return_value=CLAIMS)
    def test_signed_in_user_can_link_google(self, _v):
        user = User.objects.create_user("ann", email="ann@example.com", password="Str0ng-pass-123")
        self.assertEqual(post_google(self.client, {"credential": "t", "mode": "link"}).status_code, 403)
        self.client.force_login(user)
        self.assertEqual(post_google(self.client, {"credential": "t", "mode": "link"}).json()["ok"], True)
        user.refresh_from_db()
        self.assertEqual(user.google_sub, "g-123")
        self.client.logout()
        post_google(self.client)  # now Google signs this same account in
        self.assertEqual(User.objects.count(), 1)

    @mock.patch("accounts.views.verify_credential", return_value=CLAIMS)
    def test_google_account_cannot_be_linked_twice(self, _v):
        User.objects.create_user("first", password="x", google_sub="g-123")
        other = User.objects.create_user("other", password="Str0ng-pass-123")
        self.client.force_login(other)
        self.assertEqual(post_google(self.client, {"credential": "t", "mode": "link"}).status_code, 400)

    @mock.patch("accounts.views.verify_credential", side_effect=GoogleAuthError("Google could not verify your sign-in."))
    def test_bad_credential_is_rejected(self, _v):
        self.assertEqual(post_google(self.client).status_code, 400)

    def test_csrf_is_enforced(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(post_google(strict).status_code, 403)

    def test_button_shows_only_when_configured(self):
        self.assertContains(self.client.get(reverse("accounts:login")), "g_id_onload")
        with override_settings(GOOGLE_CLIENT_ID=""):
            self.assertNotContains(self.client.get(reverse("accounts:login")), "g_id_onload")
            self.assertEqual(post_google(self.client).status_code, 404)


class PasswordTests(TestCase):
    def test_reset_email_is_sent_only_for_password_accounts(self):
        User.objects.create_user("ann", email="ann@example.com", password="Str0ng-pass-123")
        g = User.objects.create_user("gina", email="gina@example.com")
        g.set_unusable_password()
        g.save()
        self.client.post(reverse("accounts:password_reset"), {"email": "ann@example.com"})
        self.client.post(reverse("accounts:password_reset"), {"email": "gina@example.com"})
        self.client.post(reverse("accounts:password_reset"), {"email": "nobody@example.com"})
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/accounts/reset/", mail.outbox[0].body)

    def test_all_reset_pages_render(self):
        for name in ("password_reset", "password_reset_done", "password_reset_complete"):
            self.assertEqual(self.client.get(reverse(f"accounts:{name}")).status_code, 200, name)

    def test_change_password_keeps_the_user_signed_in(self):
        user = User.objects.create_user("ann", password="Str0ng-pass-123")
        self.client.force_login(user)
        response = self.client.post(reverse("core:password"), {"old_password": "Str0ng-pass-123", "new_password1": "An0ther-long-pass-9", "new_password2": "An0ther-long-pass-9"})
        self.assertRedirects(response, reverse("core:profile"))
        user.refresh_from_db()
        self.assertTrue(user.check_password("An0ther-long-pass-9"))
        self.assertEqual(self.client.get(reverse("core:dashboard")).status_code, 200)

    def test_wrong_old_password_is_rejected(self):
        user = User.objects.create_user("ann", password="Str0ng-pass-123")
        self.client.force_login(user)
        self.client.post(reverse("core:password"), {"old_password": "nope", "new_password1": "An0ther-long-pass-9", "new_password2": "An0ther-long-pass-9"})
        user.refresh_from_db()
        self.assertTrue(user.check_password("Str0ng-pass-123"))

    def test_google_only_user_can_set_a_first_password(self):
        user = User.objects.create(username="gina", email="g@example.com", google_sub="g1")
        user.set_unusable_password()
        user.save()
        self.client.force_login(user)
        self.assertContains(self.client.get(reverse("core:password")), "Set a password")
        self.client.post(reverse("core:password"), {"new_password1": "An0ther-long-pass-9", "new_password2": "An0ther-long-pass-9"})
        user.refresh_from_db()
        self.assertTrue(user.has_usable_password())
