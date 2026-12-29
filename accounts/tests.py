from django.test import TestCase
from django.urls import reverse

from .models import User


class RegistrationTests(TestCase):
    def test_register_requires_terms(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "trader1",
                "email": "trader1@example.com",
                "password1": "Str0ng-pass-123",
                "password2": "Str0ng-pass-123",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(username="trader1").exists())

    def test_register_creates_starter_user(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "trader2",
                "email": "trader2@example.com",
                "password1": "Str0ng-pass-123",
                "password2": "Str0ng-pass-123",
                "country": "KE", "phone": "0712345678", "accepted_terms": "on",
            },
        )
        self.assertRedirects(response, reverse("core:dashboard"))
        user = User.objects.get(username="trader2")
        self.assertEqual(user.role, User.Role.STARTER)
        self.assertTrue(user.accepted_terms)
