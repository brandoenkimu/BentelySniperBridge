from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from accounts.permissions import ROLE_RANK
from trading.models import Signal

from .models import ContactMessage, Subscriber

PUBLIC = [
    "landing", "features", "how_it_works", "markets", "technology", "telegram_bot",
    "technology_models", "technology_data_warehouse", "technology_evaluation", "technology_quantum",
    "technology_ai_assistant", "technology_bridge_api", "technology_security",
    "access", "about", "faq", "risk", "terms", "privacy", "contact", "risk_calculator",
]
MEMBER_MIN = {
    "dashboard": "starter", "signals": "starter", "profile": "starter", "brokers": "starter",
    "setup_guide": "regular", "warehouse": "regular", "explorer": "regular",
    "performance": "vip", "trade_log": "vip", "watchlist": "vip", "mining": "vip",
    "research_lab": "vvip", "signals_csv": "vvip",
    "models": "regular", "downloads": "regular", "errors": "admin",
    "admin_overview": "admin", "manage_users": "admin",
}


class PublicPageTests(TestCase):
    def test_guest_can_open_every_public_page(self):
        for name in PUBLIC:
            response = self.client.get(reverse(f"core:{name}"))
            self.assertEqual(response.status_code, 200, name)

    def test_every_technology_page_has_its_heading_and_tech_nav(self):
        expected = {
            "technology": "Four layers", "technology_models": "The model catalogue", "technology_data_warehouse": "Star schema",
            "technology_evaluation": "Gates before any live money", "technology_quantum": "Our position",
            "technology_ai_assistant": "Guardrails", "technology_bridge_api": "Endpoints",
            "technology_security": "Threats and mitigations",
        }
        for name, text in expected.items():
            response = self.client.get(reverse(f"core:{name}"))
            self.assertContains(response, text, msg_prefix=name)
            self.assertContains(response, 'aria-label="Technology"', msg_prefix=name)

    def test_diagrams_render(self):
        self.assertContains(self.client.get(reverse("core:technology")), "<svg")
        self.assertContains(self.client.get(reverse("core:technology_data_warehouse")), "fact_signal")
        self.assertContains(self.client.get(reverse("core:technology_models")), "Closed bars")
        self.assertContains(self.client.get(reverse("core:technology_quantum")), "measure Z")

    def test_guest_is_sent_to_login_from_member_pages(self):
        for name in MEMBER_MIN:
            response = self.client.get(reverse(f"core:{name}"))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn(reverse("accounts:login"), response["Location"], name)

    def test_background_is_the_clean_scene_not_the_reference_screenshot(self):
        for url in (reverse("core:landing"), reverse("accounts:login"), reverse("accounts:register")):
            html = self.client.get(url).content.decode()
            self.assertNotIn("bridge.jpg", html)
            self.assertIn("bridge.svg", html)
        img = Path(settings.BASE_DIR) / "static" / "img"
        self.assertTrue((img / "bridge.svg").exists())
        self.assertFalse((img / "bridge.jpg").exists())

    def test_landing_has_no_warning_banners(self):
        html = self.client.get(reverse("core:landing")).content.decode()
        self.assertNotIn("risk-banner", html)
        self.assertNotIn("foot-fine", html)
        self.assertIn("Risk disclosure", html)  # still reachable from the footer links

    def test_other_pages_keep_a_small_risk_line_in_the_footer(self):
        self.assertContains(self.client.get(reverse("core:features")), "foot-fine")

    def test_footer_follows_the_reference(self):
        html = self.client.get(reverse("core:landing")).content.decode()
        for marker in ("foot-cta", "foot-card", "foot-water", "water-word", "Get in touch", "Privacy", "Terms"):
            self.assertIn(marker, html)

    def test_assets_are_self_hosted(self):
        html = self.client.get(reverse("core:landing")).content.decode()
        self.assertNotIn("cdn.jsdelivr.net", html)
        self.assertNotIn("fonts.googleapis.com", html)
        root = Path(settings.BASE_DIR) / "static"
        for rel in ("vendor/bootstrap/bootstrap.min.css", "vendor/bootstrap/bootstrap.bundle.min.js",
                    "vendor/bootstrap-icons/bootstrap-icons.min.css", "vendor/bootstrap-icons/fonts/bootstrap-icons.woff2",
                    "vendor/chartjs/chart.umd.js", "fonts/inter-latin-400-normal.woff2"):
            self.assertTrue((root / rel).exists(), rel)

    def test_unknown_url_shows_friendly_404(self):
        response = self.client.get("/definitely-not-a-page/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "find that page", status_code=404)


class SubscribeTests(TestCase):
    def test_footer_signup_saves_email_once(self):
        for _ in range(2):
            self.client.post(reverse("core:subscribe"), {"email": "Reader@Example.com"})
        self.assertEqual(Subscriber.objects.count(), 1)
        self.assertEqual(Subscriber.objects.get().email, "reader@example.com")

    def test_invalid_email_is_rejected(self):
        self.client.post(reverse("core:subscribe"), {"email": "nope"})
        self.assertEqual(Subscriber.objects.count(), 0)


class RoleMatrixTests(TestCase):
    def test_each_role_sees_exactly_its_pages(self):
        for role in ROLE_RANK:
            user = User.objects.create_user(f"user_{role}", password="Str0ng-pass-123", role=role)
            self.client.force_login(user)
            for name, minimum in MEMBER_MIN.items():
                expected = 200 if ROLE_RANK[role] >= ROLE_RANK[minimum] else 403
                response = self.client.get(reverse(f"core:{name}"))
                self.assertEqual(response.status_code, expected, f"{role} -> {name}")
            self.client.logout()

    def test_forbidden_page_explains_access_levels(self):
        self.client.force_login(User.objects.create_user("s", password="Str0ng-pass-123"))
        response = self.client.get(reverse("core:performance"))
        self.assertContains(response, "higher access level", status_code=403)

    def test_dashboard_shows_every_feature_with_locks(self):
        self.client.force_login(User.objects.create_user("st", password="Str0ng-pass-123"))
        html = self.client.get(reverse("core:dashboard")).content.decode()
        for title in ("Broker accounts", "Plans and billing", "Models", "Downloads", "Data warehouse", "Signal mining", "Research lab", "Error tracker", "Manage users"):
            self.assertIn(title, html)
        self.assertIn("locked-feat", html)
        admin = User.objects.create_user("ad", password="Str0ng-pass-123", role="admin")
        self.client.force_login(admin)
        self.assertNotIn("locked-feat", self.client.get(reverse("core:dashboard")).content.decode())


class SignalsPageTests(TestCase):
    def setUp(self):
        for i in range(15):
            Signal.objects.create(symbol="EURUSD" if i % 2 else "GBPUSD", timeframe="H1",
                                  direction="hold", probability_up=0.5, price=1.1)

    def test_starter_sees_only_ten(self):
        self.client.force_login(User.objects.create_user("st", password="Str0ng-pass-123"))
        self.assertEqual(len(self.client.get(reverse("core:signals")).context["signals"]), 10)

    def test_regular_sees_history_and_can_filter(self):
        self.client.force_login(User.objects.create_user("rg", password="Str0ng-pass-123", role="regular"))
        self.assertEqual(len(self.client.get(reverse("core:signals")).context["signals"]), 15)
        filtered = self.client.get(reverse("core:signals"), {"symbol": "eurusd"})
        self.assertEqual({s.symbol for s in filtered.context["signals"]}, {"EURUSD"})

    def test_csv_export_for_vvip(self):
        self.client.force_login(User.objects.create_user("vv", password="Str0ng-pass-123", role="vvip"))
        response = self.client.get(reverse("core:signals_csv"))
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn("time_utc,symbol", response.content.decode().splitlines()[0])


class ContactTests(TestCase):
    def test_contact_form_saves_message(self):
        self.client.post(reverse("core:contact"), {"name": "A", "email": "a@example.com", "subject": "Hi", "message": "Hello", "website": ""})
        self.assertEqual(ContactMessage.objects.count(), 1)

    def test_contact_honeypot_discards_bots(self):
        self.client.post(reverse("core:contact"), {"name": "A", "email": "a@example.com", "subject": "Hi", "message": "Hello", "website": "http://spam"})
        self.assertEqual(ContactMessage.objects.count(), 0)


class SetRoleTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("boss", password="Str0ng-pass-123", role="admin")
        self.member = User.objects.create_user("member", password="Str0ng-pass-123")

    def test_admin_can_change_another_users_role(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("core:set_role", args=[self.member.id]), {"role": "vip"})
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, "vip")

    def test_admin_cannot_change_own_role(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("core:set_role", args=[self.admin.id]), {"role": "starter"})
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, "admin")

    def test_invalid_role_is_ignored(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("core:set_role", args=[self.member.id]), {"role": "superhero"})
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, "starter")

    def test_non_admin_cannot_change_roles(self):
        self.client.force_login(self.member)
        response = self.client.post(reverse("core:set_role", args=[self.member.id]), {"role": "admin"})
        self.assertEqual(response.status_code, 403)
        self.member.refresh_from_db()
        self.assertEqual(self.member.role, "starter")


class BillingPagesNeedLoginTests(TestCase):
    def test_billing_home_needs_login(self):
        self.assertEqual(self.client.get(reverse("billing:home")).status_code, 302)
        self.assertEqual(self.client.get(reverse("billing:pricing")).status_code, 200)
