import hashlib
import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

ONLINE_SECONDS = 300


class BrokerAccount(models.Model):
    """A user's demo account, registered by number only.

    No broker password is ever stored. The account gets a connection token; the
    bridge agent on the user's own machine uses it to push data to this site.
    """

    class Kind(models.TextChoices):
        DEMO = "demo", "Demo"
        LIVE = "live", "Real"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="broker_accounts")
    label = models.CharField(max_length=80)
    broker = models.CharField(max_length=80)
    server = models.CharField(max_length=120)
    login = models.CharField(max_length=20)
    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.DEMO)
    currency = models.CharField(max_length=8, default="USD")
    token_hash = models.CharField(max_length=64, unique=True)
    token_prefix = models.CharField(max_length=12)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(null=True, blank=True)
    balance = models.FloatField(null=True, blank=True)
    equity = models.FloatField(null=True, blank=True)
    leverage = models.IntegerField(null=True, blank=True)
    open_positions = models.IntegerField(default=0)

    class Meta:
        ordering = ["label"]
        unique_together = ("user", "server", "login")

    def __str__(self):
        return f"{self.label} ({self.server} {self.login})"

    @staticmethod
    def hash_token(token):
        return hashlib.sha256(token.encode()).hexdigest()

    @classmethod
    def new_token(cls):
        """Return (plaintext, hash, prefix). Only the hash is stored."""
        token = "bsb_" + secrets.token_urlsafe(32)
        return token, cls.hash_token(token), token[:8]

    @classmethod
    def authenticate(cls, token):
        return cls.objects.filter(token_hash=cls.hash_token(token), is_active=True).select_related("user").first()

    def rotate_token(self):
        token, self.token_hash, self.token_prefix = self.new_token()
        self.save(update_fields=["token_hash", "token_prefix"])
        return token

    @property
    def status(self):
        if not self.last_seen:
            return "never"
        age = (timezone.now() - self.last_seen).total_seconds()
        return "online" if age <= ONLINE_SECONDS else "offline"


class EquitySnapshot(models.Model):
    """Fact table: one account reading."""

    account = models.ForeignKey(BrokerAccount, on_delete=models.CASCADE, related_name="snapshots")
    balance = models.FloatField()
    equity = models.FloatField()
    margin_free = models.FloatField(null=True, blank=True)
    open_positions = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class PriceBar(models.Model):
    """Fact table: one closed candle. `time` is the bar's open time (UTC)."""

    symbol = models.CharField(max_length=30)
    timeframe = models.CharField(max_length=10)
    time = models.DateTimeField()
    open = models.FloatField()
    high = models.FloatField()
    low = models.FloatField()
    close = models.FloatField()
    volume = models.FloatField(default=0)

    class Meta:
        ordering = ["-time"]
        unique_together = ("symbol", "timeframe", "time")
        indexes = [models.Index(fields=["symbol", "timeframe", "-time"])]


class Signal(models.Model):
    """Fact table: one model output. `account` is empty for platform-wide signals."""

    class Direction(models.TextChoices):
        BUY = "buy", "Buy"
        SELL = "sell", "Sell"
        HOLD = "hold", "Hold"

    account = models.ForeignKey(BrokerAccount, null=True, blank=True, on_delete=models.CASCADE, related_name="signals")
    symbol = models.CharField(max_length=30)
    timeframe = models.CharField(max_length=10)
    direction = models.CharField(max_length=5, choices=Direction.choices)
    probability_up = models.FloatField()
    price = models.FloatField()
    model = models.CharField(max_length=40, blank=True, default="")
    reason = models.CharField(max_length=300, blank=True, default="")
    bar_time = models.DateTimeField(null=True, blank=True)  # open time of the last closed bar used
    created_at = models.DateTimeField(auto_now_add=True)
    # Filled in by the warehouse once the next bar has closed.
    outcome_return = models.FloatField(null=True, blank=True)
    hit = models.BooleanField(null=True, blank=True)
    evaluated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.symbol} {self.timeframe} {self.direction} @ {self.created_at:%Y-%m-%d %H:%M}"


class Trade(models.Model):
    """Fact table: an order placed on a demo account."""

    account = models.ForeignKey(BrokerAccount, null=True, blank=True, on_delete=models.CASCADE, related_name="trades")
    symbol = models.CharField(max_length=30)
    side = models.CharField(max_length=4)
    volume = models.FloatField()
    entry_price = models.FloatField()
    stop_loss = models.FloatField()
    ticket = models.BigIntegerField()
    mode = models.CharField(max_length=10, default="demo")
    signal = models.ForeignKey(Signal, null=True, blank=True, on_delete=models.SET_NULL)
    reason = models.CharField(max_length=400, blank=True, default="")
    profit = models.FloatField(null=True, blank=True)  # net of swap and commission, in account currency
    closed_at = models.DateTimeField(null=True, blank=True)
    close_reason = models.CharField(max_length=80, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.side.upper()} {self.volume} {self.symbol} (ticket {self.ticket})"


class DailyBaseline(models.Model):
    """Equity at the start of each UTC day, used for the daily loss limit."""

    day = models.DateField(unique=True)
    start_equity = models.FloatField()

    def __str__(self):
        return f"{self.day}: {self.start_equity:.2f}"


class WatchedSymbol(models.Model):
    """A symbol and timeframe the bridge scores on every run."""

    symbol = models.CharField(max_length=30)
    timeframe = models.CharField(max_length=10, default="H1")
    enabled = models.BooleanField(default=False)
    model = models.CharField(max_length=20, default="logistic", help_text="Which model scores this symbol")

    class Meta:
        ordering = ["symbol", "timeframe"]
        unique_together = ("symbol", "timeframe")

    def __str__(self):
        return f"{self.symbol} {self.timeframe} ({'on' if self.enabled else 'off'})"


class ModelRun(models.Model):
    """One walk-forward evaluation of one model on one symbol and timeframe."""

    model = models.CharField(max_length=20)
    symbol = models.CharField(max_length=30)
    timeframe = models.CharField(max_length=10)
    source = models.CharField(max_length=12, default="db")  # db, csv or synthetic
    bars = models.PositiveIntegerField(default=0)
    train_bars = models.PositiveIntegerField(default=0)
    signals = models.PositiveIntegerField(default=0)
    hits = models.PositiveIntegerField(default=0)
    hit_rate = models.FloatField(null=True, blank=True)
    lo = models.FloatField(default=0)
    hi = models.FloatField(default=0)
    accuracy_all = models.FloatField(null=True, blank=True)
    verdict = models.CharField(max_length=40, blank=True)
    seconds = models.FloatField(default=0)
    published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.model} {self.symbol} {self.timeframe}: {self.verdict}"
