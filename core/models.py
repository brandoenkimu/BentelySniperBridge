from django.db import models


class ContactMessage(models.Model):
    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=200)
    message = models.TextField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)
    handled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.subject} ({self.email})"


class Subscriber(models.Model):
    """Email list for research notes (footer sign-up)."""

    email = models.EmailField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.email


class ErrorLog(models.Model):
    """One row per distinct error (grouped by fingerprint), with a running count."""

    class Source(models.TextChoices):
        WEB = "web", "Website"
        API = "api", "Agent API"
        AGENT = "agent", "Agent"
        PAYMENT = "payment", "Payments"
        TELEGRAM = "telegram", "Telegram"
        MODEL = "model", "Models"

    fingerprint = models.CharField(max_length=64, unique=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.WEB)
    message = models.TextField(blank=True)
    exception_type = models.CharField(max_length=120, blank=True)
    traceback = models.TextField(blank=True)
    path = models.CharField(max_length=200, blank=True)
    method = models.CharField(max_length=8, blank=True)
    status_code = models.PositiveSmallIntegerField(null=True, blank=True)
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    count = models.PositiveIntegerField(default=1)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField()
    resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["resolved", "-last_seen"]

    def __str__(self):
        return f"[{self.source}] {self.exception_type or 'message'}: {self.message[:60]}"


class Announcement(models.Model):
    """A message from the administrator shown on every member's notification page."""

    title = models.CharField(max_length=100)
    body = models.CharField(max_length=500)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class UserSession(models.Model):
    """One signed-in browser, so members can see and end their logins."""

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="web_sessions")
    session_key = models.CharField(max_length=40, unique=True)
    ip = models.CharField(max_length=45, blank=True)
    device = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-last_seen"]


class ControlJob(models.Model):
    """A request from the control panel, carried out by `manage.py worker` on the MT5 computer."""

    kind = models.CharField(max_length=8)  # train, agent or voter
    symbol = models.CharField(max_length=30, blank=True)
    timeframe = models.CharField(max_length=4, blank=True)
    interval = models.PositiveIntegerField(default=60)
    status = models.CharField(max_length=10, default="queued")  # queued, running, stopping, done, failed, stopped
    log = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class WorkerState(models.Model):
    """Heartbeat of the worker and the symbols its broker offers."""

    last_seen = models.DateTimeField()
    symbols = models.TextField(blank=True)
