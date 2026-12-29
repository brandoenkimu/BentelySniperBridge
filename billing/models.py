from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone

from accounts.permissions import ROLE_RANK


class Plan(models.Model):
    """A paid plan. Prices are set by the administrator in the Django admin."""

    class PlanRole(models.TextChoices):
        REGULAR = "regular", "Regular"
        VIP = "vip", "VIP"
        VVIP = "vvip", "VVIP"

    code = models.SlugField(unique=True)
    name = models.CharField(max_length=60)
    role = models.CharField(max_length=20, choices=PlanRole.choices)
    price_kes = models.PositiveIntegerField(help_text="Whole Kenyan shillings")
    duration_days = models.PositiveIntegerField(default=30)
    tagline = models.CharField(max_length=140, blank=True)
    features = models.TextField(blank=True, help_text="One feature per line")
    is_active = models.BooleanField(default=True)
    sort = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort", "price_kes"]

    def __str__(self):
        return f"{self.name} (KES {self.price_kes})"

    @property
    def feature_list(self):
        return [line.strip() for line in self.features.splitlines() if line.strip()]


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Waiting for payment"
        SUCCESS = "success", "Paid"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="payments")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="payments")
    amount = models.PositiveIntegerField()
    phone = models.CharField(max_length=15)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    merchant_request_id = models.CharField(max_length=64, blank=True)
    checkout_request_id = models.CharField(max_length=64, blank=True, db_index=True)
    mpesa_receipt = models.CharField(max_length=32, blank=True)
    result_code = models.IntegerField(null=True, blank=True)
    result_desc = models.CharField(max_length=255, blank=True)
    raw_callback = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} {self.plan.code} KES {self.amount} {self.status}"


class Subscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    expires_at = models.DateTimeField()
    source = models.CharField(max_length=12, default="mpesa")  # mpesa or admin
    payment = models.ForeignKey(Payment, null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-expires_at"]

    def __str__(self):
        return f"{self.user} {self.plan.code} until {self.expires_at:%Y-%m-%d}"

    @property
    def is_active(self):
        now = timezone.now()
        return self.starts_at <= now < self.expires_at


def active_subscriptions(user):
    now = timezone.now()
    return Subscription.objects.filter(user=user, starts_at__lte=now, expires_at__gt=now).select_related("plan")


def best_active_role(user):
    """Highest role among the user's active subscriptions, or None."""
    roles = [s.plan.role for s in active_subscriptions(user)]
    return max(roles, key=lambda r: ROLE_RANK.get(r, 0), default=None)


def grant_subscription(user, plan, payment=None, source="mpesa"):
    """Give `plan` for its duration. Paying again for the same plan extends it."""
    now = timezone.now()
    same = active_subscriptions(user).filter(plan=plan).order_by("-expires_at").first()
    start = same.expires_at if same else now
    sub = Subscription.objects.create(
        user=user, plan=plan, starts_at=now, expires_at=start + timedelta(days=plan.duration_days),
        source=source, payment=payment,
    )
    user.__dict__.pop("_effective_role", None)
    return sub


class CryptoOrder(models.Model):
    """A USDT payment, matched on chain by its unique amount."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="crypto_orders")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=12, decimal_places=4)
    address = models.CharField(max_length=64)
    status = models.CharField(max_length=8, default="pending")  # pending, paid or expired
    txid = models.CharField(max_length=80, null=True, blank=True, unique=True)
    from_address = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["amount"], condition=models.Q(status="pending"),
                                               name="one_pending_order_per_amount")]
