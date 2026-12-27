"""Data warehouse helpers: who sees what, outcome evaluation and signal mining.

Star schema: fact tables (signals, trades, equity snapshots, price bars) joined to
dimensions (broker account, symbol/timeframe, user role, time).
"""
from collections import defaultdict
from datetime import timedelta

from django.db.models import Q
from django.utils import timezone

from .models import BrokerAccount, EquitySnapshot, PriceBar, Signal, Trade
from .stats import MIN_SIGNALS_FOR_VERDICT, verdict, wilson  # noqa: F401  (re-exported)

TF_SECONDS = {"M1": 60, "M5": 300, "M15": 900, "M30": 1800, "H1": 3600, "H4": 14400, "D1": 86400, "W1": 604800}


# ---------- who sees what ----------

def _is_admin(user):
    return user.is_authenticated and user.is_admin_role


def accounts_for(user):
    return BrokerAccount.objects.all() if _is_admin(user) else BrokerAccount.objects.filter(user=user)


def signals_for(user):
    """Platform-wide signals plus the user's own. Admins see everything."""
    if _is_admin(user):
        return Signal.objects.all()
    return Signal.objects.filter(Q(account__isnull=True) | Q(account__user=user))


def trades_for(user):
    if _is_admin(user):
        return Trade.objects.all()
    return Trade.objects.filter(Q(account__isnull=True) | Q(account__user=user))


def snapshots_for(user):
    return EquitySnapshot.objects.filter(account__in=accounts_for(user))


# ---------- outcome evaluation ----------

def evaluate_signals(symbol=None, timeframe=None, limit=2000):
    """Score signals once the next bar has closed. Returns how many were scored.

    The outcome is the move from the signal's price (close of its last bar) to the
    close of the following bar. It is gross: spread and commission are not included.
    """
    qs = Signal.objects.filter(outcome_return__isnull=True, bar_time__isnull=False).exclude(direction="hold")
    if symbol:
        qs = qs.filter(symbol=symbol)
    if timeframe:
        qs = qs.filter(timeframe=timeframe)
    done = 0
    for s in qs.order_by("bar_time")[:limit]:
        seconds = TF_SECONDS.get(s.timeframe)
        if not seconds or not s.price:
            continue
        nxt = PriceBar.objects.filter(symbol=s.symbol, timeframe=s.timeframe, time=s.bar_time + timedelta(seconds=seconds)).first()
        if nxt is None:
            continue
        ret = (nxt.close - s.price) / s.price
        s.outcome_return = ret
        s.hit = ret > 0 if s.direction == "buy" else ret < 0
        s.evaluated_at = timezone.now()
        s.save(update_fields=["outcome_return", "hit", "evaluated_at"])
        done += 1
    return done


# ---------- mining ----------

def overall_hit_rate(signals):
    rows = list(signals.filter(hit__isnull=False).values_list("hit", flat=True)[:50000])
    n, hits = len(rows), sum(1 for h in rows if h)
    lo, hi = wilson(hits, n)
    return {"n": n, "hits": hits, "rate": (hits / n) if n else None, "lo": lo, "hi": hi, "verdict": verdict(n, lo, hi)}


def hit_rates(signals):
    """Hit rate per symbol, timeframe and direction, with a Wilson interval."""
    groups = defaultdict(lambda: [0, 0, 0.0])
    for s in signals.filter(hit__isnull=False).values("symbol", "timeframe", "direction", "hit", "outcome_return")[:50000]:
        g = groups[(s["symbol"], s["timeframe"], s["direction"])]
        g[0] += 1
        g[1] += 1 if s["hit"] else 0
        g[2] += s["outcome_return"] if s["direction"] == "buy" else -s["outcome_return"]
    rows = []
    for (symbol, timeframe, direction), (n, hits, total) in groups.items():
        lo, hi = wilson(hits, n)
        rows.append({
            "symbol": symbol, "timeframe": timeframe, "direction": direction,
            "n": n, "hits": hits, "rate": hits / n, "lo": lo, "hi": hi,
            "mean_return": total / n, "verdict": verdict(n, lo, hi),
        })
    rows.sort(key=lambda r: (-r["n"], r["symbol"]))
    return rows


# ---------- chart data ----------

def daily_counts(signals, days=14):
    end = timezone.now().date()
    start = end - timedelta(days=days - 1)
    buckets = {start + timedelta(days=i): {"buy": 0, "sell": 0, "hold": 0} for i in range(days)}
    since = timezone.now() - timedelta(days=days)
    for created, direction in signals.filter(created_at__gte=since).values_list("created_at", "direction"):
        day = timezone.localtime(created).date()
        if day in buckets:
            buckets[day][direction] += 1
    ordered = sorted(buckets)
    return {
        "labels": [d.strftime("%d %b") for d in ordered],
        "buy": [buckets[d]["buy"] for d in ordered],
        "sell": [buckets[d]["sell"] for d in ordered],
        "hold": [buckets[d]["hold"] for d in ordered],
    }


def equity_series(account, limit=300):
    if account is None:
        return {"labels": [], "values": []}
    rows = list(account.snapshots.order_by("-created_at").values_list("created_at", "equity")[:limit])[::-1]
    return {"labels": [r[0].strftime("%d %b %H:%M") for r in rows], "values": [round(r[1], 2) for r in rows]}


def table_stats(user):
    def row(name, qs, field, note):
        latest = qs.order_by("-" + field).values_list(field, flat=True).first()
        return {"name": name, "rows": qs.count(), "latest": latest, "note": note}

    return [
        row("fact_signal", signals_for(user), "created_at", "Model outputs and their outcomes"),
        row("fact_trade", trades_for(user), "created_at", "Demo orders"),
        row("fact_equity", snapshots_for(user), "created_at", "Account snapshots"),
        row("fact_bar", PriceBar.objects.all(), "time", "Closed price bars"),
        row("dim_account", accounts_for(user), "created_at", "Connected demo accounts"),
    ]
