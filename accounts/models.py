from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Platform user with an access role.

    Roles control which in-app tools a user can see. They are not a promise
    of returns and do not, by themselves, grant any trading authority.
    """

    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        VVIP = "vvip", "VVIP"
        VIP = "vip", "VIP"
        REGULAR = "regular", "Regular"
        STARTER = "starter", "Starter"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.STARTER)
    accepted_terms = models.BooleanField(default=False)
    telegram_chat_id = models.CharField(max_length=64, blank=True)
    telegram_username = models.CharField(max_length=64, blank=True)
    telegram_linked_at = models.DateTimeField(null=True, blank=True)
    phone = models.CharField(max_length=15, blank=True)  # Kenyan number in 2547XXXXXXXX form
    country = models.CharField(max_length=2, blank=True)
    timezone = models.CharField(max_length=64, default="Africa/Nairobi")
    notify_signals = models.BooleanField(default=True)
    notify_trades = models.BooleanField(default=True)
    google_sub = models.CharField(max_length=64, null=True, blank=True, unique=True)

    RANK = {"starter": 1, "regular": 2, "vip": 3, "vvip": 4, "admin": 5}

    def refresh_from_db(self, *args, **kwargs):
        self.__dict__.pop("_effective_role", None)
        return super().refresh_from_db(*args, **kwargs)

    @property
    def effective_role(self):
        """The role the user actually has: the higher of the role an administrator set
        and the role of any active paid plan. Superusers are always admin."""
        if self.is_superuser:
            return "admin"
        cached = self.__dict__.get("_effective_role")
        if cached:
            return cached
        role = self.role
        if self.pk:
            from billing.models import best_active_role

            paid = best_active_role(self)
            if paid and self.RANK.get(paid, 0) > self.RANK.get(role, 0):
                role = paid
        self.__dict__["_effective_role"] = role
        return role

    @property
    def effective_role_display(self):
        return dict(self.Role.choices).get(self.effective_role, self.effective_role.title())

    @property
    def has_paid_access(self):
        """Paid plans (or an administrator-granted level) unlock models, the agent and Telegram alerts."""
        return self.RANK.get(self.effective_role, 0) >= self.RANK["regular"]

    def _at_least(self, *roles):
        return self.effective_role in roles

    @property
    def is_regular_or_above(self):
        return self._at_least("regular", "vip", "vvip", "admin")

    @property
    def is_vip_or_above(self):
        return self._at_least("vip", "vvip", "admin")

    @property
    def is_vvip_or_above(self):
        return self._at_least("vvip", "admin")

    @property
    def is_admin_role(self):
        return self._at_least("admin")
