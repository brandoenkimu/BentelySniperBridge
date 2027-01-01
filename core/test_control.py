from django.test import TestCase
from django.urls import reverse

from accounts.models import User

from trading.management.commands.worker import command_for
from .models import ControlJob, UserSession


class ControlTests(TestCase):
    def test_only_admins_queue_jobs_and_input_is_checked(self):
        self.client.force_login(User.objects.create_user("m", password="pw-123456789"))
        self.assertNotEqual(self.client.get(reverse("core:control")).status_code, 200)
        self.client.force_login(User.objects.create_superuser("boss", "b@x.com", "pw-123456789"))
        self.client.post(reverse("core:control_action"), {"kind": "voter", "symbol": "XAUUSD; del x"})
        self.assertFalse(ControlJob.objects.exists())
        self.client.post(reverse("core:control_action"), {"kind": "agent", "interval": "30"})
        self.assertEqual(command_for(ControlJob.objects.get())[-2:], ["--interval", "30"])
        self.assertEqual(self.client.get(reverse("core:control")).status_code, 200)

    def test_sessions_are_listed_and_can_be_ended(self):
        user = User.objects.create_user("s", password="pw-123456789")
        self.client.force_login(user)
        self.client.get(reverse("core:sessions"))
        row = UserSession.objects.get(user=user)
        other = self.client_class()
        other.force_login(user)
        other.get(reverse("core:sessions"))
        other.post(reverse("core:end_session"), {"pk": "others"})
        self.assertFalse(UserSession.objects.filter(pk=row.pk).exists())
        self.assertEqual(self.client.get(reverse("core:sessions")).status_code, 302)
