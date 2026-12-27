import io
import re
import zipfile
from unittest import mock

from django.core.exceptions import PermissionDenied
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse

from accounts.models import User
from billing.models import Plan, grant_subscription
from trading.models import BrokerAccount

from .errors import record_error
from .middleware import ErrorTrackingMiddleware
from .models import ErrorLog


def make_account(user, label="Main", login="1234567"):
    account = BrokerAccount(user=user, label=label, broker="B", server="MetaQuotes-Demo", login=login)
    token, account.token_hash, account.token_prefix = BrokerAccount.new_token()
    account.save()
    return account, token


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", email="ann@example.com", password="Str0ng-pass-123")
        self.client.force_login(self.user)

    def data(self, **extra):
        base = {"first_name": "Ann", "last_name": "Mwangi", "email": "ann@example.com", "phone": "", "country": "KE", "timezone": "Africa/Nairobi"}
        base.update(extra)
        return base

    def test_details_and_notification_choices_are_saved(self):
        self.client.post(reverse("core:profile"), self.data(phone="0712 345 678", notify_trades="on"))
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.phone, self.user.country), ("Ann", "254712345678", "KE"))
        self.assertTrue(self.user.notify_trades)
        self.assertFalse(self.user.notify_signals)  # unticked boxes mean off

    def test_bad_phone_and_duplicate_email_are_rejected(self):
        User.objects.create_user("bob", email="bob@example.com", password="x")
        self.assertContains(self.client.post(reverse("core:profile"), self.data(phone="12345")), "Kenyan M-Pesa number")
        self.assertContains(self.client.post(reverse("core:profile"), self.data(email="BOB@example.com")), "Another account already uses this email")

    def test_page_shows_each_section(self):
        page = self.client.get(reverse("core:profile")).content.decode()
        for text in ("Personal details", "Telegram", "Sign-in and security", "Broker accounts", "Delete my account", "Change password"):
            self.assertIn(text, page)

    def test_delete_needs_the_exact_username_and_removes_everything(self):
        make_account(self.user)
        self.client.post(reverse("core:delete_account"), {"confirm": "wrong"})
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.client.post(reverse("core:delete_account"), {"confirm": "ann"})
        self.assertFalse(User.objects.filter(username="ann").exists())
        self.assertEqual(BrokerAccount.objects.count(), 0)
        self.assertEqual(self.client.get(reverse("core:dashboard")).status_code, 302)


@override_settings(SITE_URL="https://site.example")
class DownloadTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("ann", password="Str0ng-pass-123", role="regular")
        self.account, self.old_token = make_account(self.user)
        self.client.force_login(self.user)

    def test_free_users_cannot_download(self):
        free = User.objects.create_user("free", password="Str0ng-pass-123")
        self.client.force_login(free)
        self.assertEqual(self.client.get(reverse("core:downloads")).status_code, 403)

    def test_zip_is_pre_filled_with_a_working_token_and_no_password(self):
        response = self.client.post(reverse("core:agent_download", args=[self.account.pk]))
        self.assertEqual(response["Content-Type"], "application/zip")
        files = zipfile.ZipFile(io.BytesIO(response.content))
        names = set(files.namelist())
        for needed in (".env", "start.bat", "README.txt", "agent.py", "strategy.py", "quantum.py", "mlmodels.py", "modelinfo.py", "risk.py", "requirements.txt"):
            self.assertIn(needed, names)
        env = files.read(".env").decode()
        token = re.search(r"BRIDGE_TOKEN=(\S+)", env).group(1)
        self.assertIn("BRIDGE_URL=https://site.example", env)
        self.assertIn("MT5_LOGIN=1234567", env)
        self.assertIn("MT5_SERVER=MetaQuotes-Demo", env)
        self.assertRegex(env, r"MT5_PASSWORD=\n")  # left empty on purpose
        self.assertEqual(BrokerAccount.authenticate(token), self.account)
        self.assertIsNone(BrokerAccount.authenticate(self.old_token))  # the earlier token is dead
        self.assertIn(b"\r\n", files.read("start.bat"))
        self.assertNotIn(token.encode(), files.read("agent.py"))

    def test_only_the_owner_can_download_and_only_by_post(self):
        other = User.objects.create_user("eve", password="Str0ng-pass-123", role="vvip")
        self.client.force_login(other)
        self.assertEqual(self.client.post(reverse("core:agent_download", args=[self.account.pk])).status_code, 404)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("core:agent_download", args=[self.account.pk])).status_code, 405)


class OnboardingAndSiteTests(TestCase):
    def test_checklist_tracks_progress_and_disappears_when_complete(self):
        user = User.objects.create_user("ann", password="Str0ng-pass-123")
        self.client.force_login(user)
        page = self.client.get(reverse("core:dashboard"))
        self.assertContains(page, "Get set up")
        self.assertEqual(page.context["onboarding"]["done"], 1)
        grant_subscription(user, Plan.objects.get(code="regular"))
        user.telegram_chat_id = "111"
        user.save()
        acct, _ = make_account(user)
        from django.utils import timezone
        BrokerAccount.objects.filter(pk=acct.pk).update(last_seen=timezone.now())
        page = self.client.get(reverse("core:dashboard"))
        self.assertTrue(page.context["onboarding"]["complete"])
        self.assertNotContains(page, "Get set up")

    def test_service_worker_stub_silences_stray_requests(self):
        response = self.client.get("/sw.js")
        self.assertEqual(response["Content-Type"], "application/javascript")
        self.assertIn("unregister", response.content.decode())

    def test_every_footer_link_works_for_guests_and_members(self):
        for logged_in in (False, True):
            client = Client()
            if logged_in:
                client.force_login(User.objects.create_user("m", password="Str0ng-pass-123", role="regular"))
            html = client.get(reverse("core:landing")).content.decode()
            footer = html[html.index("<footer"):html.index("</footer>")]
            links = set(re.findall(r'href="(/[^"#]*)"', footer))
            self.assertGreater(len(links), 15)
            for link in links:
                self.assertLess(client.get(link).status_code, 400, link)

    def test_no_hosting_talk_anywhere_on_the_site(self):
        urls = [reverse(f"core:{n}") for n in ("landing", "features", "how_it_works", "markets", "technology", "technology_models", "technology_data_warehouse",
                                                "technology_evaluation", "technology_quantum", "technology_ai_assistant", "technology_bridge_api",
                                                "technology_security", "access", "about", "faq", "risk", "terms", "privacy", "telegram_bot")]
        urls += [reverse("billing:pricing"), reverse("accounts:login")]
        for url in urls:
            self.assertNotIn("vercel", self.client.get(url).content.decode().lower(), url)
        self.assertEqual(self.client.get("/technology/vercel/").status_code, 404)

    def test_pricing_is_reachable_from_the_navigation_and_footer(self):
        html = self.client.get(reverse("core:landing")).content.decode()
        self.assertGreaterEqual(html.count(reverse("billing:pricing")), 3)


class ErrorTrackingTests(TestCase):
    def boom(self):
        raise ValueError("kaboom")

    def hit(self, exc_factory):
        request = RequestFactory().get("/somewhere/")
        try:
            exc_factory()
        except Exception as exc:  # noqa: BLE001
            ErrorTrackingMiddleware(lambda r: None).process_exception(request, exc)

    def test_same_error_is_grouped_and_counted(self):
        for _ in range(3):
            self.hit(self.boom)
        entry = ErrorLog.objects.get()
        self.assertEqual((entry.count, entry.exception_type, entry.source, entry.path), (3, "ValueError", "web", "/somewhere/"))
        self.assertIn("kaboom", entry.traceback)

    def test_not_found_and_permission_errors_are_not_bugs(self):
        from django.http import Http404
        self.hit(lambda: (_ for _ in ()).throw(Http404()))
        self.hit(lambda: (_ for _ in ()).throw(PermissionDenied()))
        self.assertEqual(ErrorLog.objects.count(), 0)

    def test_a_returning_error_reopens(self):
        self.hit(self.boom)
        ErrorLog.objects.update(resolved=True)
        self.hit(self.boom)
        self.assertFalse(ErrorLog.objects.get().resolved)

    def test_tracking_never_breaks_the_request(self):
        with mock.patch("core.models.ErrorLog.objects.get_or_create", side_effect=RuntimeError("database down")):
            self.assertIsNone(record_error("web", "something"))

    def test_real_request_failure_is_captured_and_not_hidden(self):
        with mock.patch("core.views.render", side_effect=RuntimeError("template exploded")):
            response = Client(raise_request_exception=False).get("/")
        self.assertEqual(response.status_code, 500)
        entry = ErrorLog.objects.get()
        self.assertEqual((entry.path, entry.status_code, entry.source), ("/", 500, "web"))

    @mock.patch("telegram_bot.notify.send_message", return_value=True)
    def test_admins_are_told_about_new_errors_only_once(self, send):
        User.objects.create_user("boss", password="x", role="admin", telegram_chat_id="999")
        record_error("web", exc=ValueError("same"))
        self.assertEqual(send.call_count, 1)
        self.assertIn("ValueError", send.call_args.args[0])
        for _ in range(2):
            try:
                raise ValueError("same")  # same type and place: the same error
            except ValueError as exc:
                record_error("web", exc=exc)
        self.assertEqual(ErrorLog.objects.count(), 2)

    def test_error_pages_are_admin_only_and_resolve_and_delete_work(self):
        record_error("web", "Something odd")
        entry = ErrorLog.objects.get()
        self.client.force_login(User.objects.create_user("m", password="Str0ng-pass-123", role="vvip"))
        self.assertEqual(self.client.get(reverse("core:errors")).status_code, 403)
        self.assertEqual(self.client.post(reverse("core:error_toggle", args=[entry.pk])).status_code, 403)
        self.client.force_login(User.objects.create_user("boss", password="Str0ng-pass-123", role="admin"))
        self.assertContains(self.client.get(reverse("core:errors")), "Something odd")
        self.client.post(reverse("core:error_toggle", args=[entry.pk]))
        entry.refresh_from_db()
        self.assertTrue(entry.resolved)
        self.assertNotContains(self.client.get(reverse("core:errors")), "Something odd")
        self.assertContains(self.client.get(reverse("core:errors"), {"show": "resolved"}), "Something odd")
        self.client.post(reverse("core:error_delete", args=[entry.pk]))
        self.assertEqual(ErrorLog.objects.count(), 0)

    def test_agents_can_report_errors_through_the_api(self):
        user = User.objects.create_user("ann", password="x", role="regular")
        _, token = make_account(user)
        post = lambda body, t=token: self.client.post(reverse("api:errors"), body, content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {t}")
        self.assertEqual(post({"message": "MT5 initialize failed", "where": "EURUSD H1"}).status_code, 201)
        self.assertEqual(post({}).status_code, 400)
        self.assertEqual(post({"message": "x"}, t="bsb_wrong").status_code, 401)
        entry = ErrorLog.objects.get()
        self.assertEqual(entry.source, "agent")
        self.assertIn("MT5 initialize failed", entry.message)
