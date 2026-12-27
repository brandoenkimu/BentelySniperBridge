import csv
from datetime import datetime, timedelta

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.permissions import require_role
from trading import warehouse
from trading.models import PriceBar

TABLES = {
    "signals": {
        "label": "Signals", "time": "created_at", "symbol": "symbol", "source": warehouse.signals_for,
        "fields": ["created_at", "symbol", "timeframe", "direction", "probability_up", "price", "hit", "outcome_return"],
        "headers": ["Time (UTC)", "Symbol", "TF", "Direction", "P(up)", "Price", "Hit", "Next-bar return"],
    },
    "trades": {
        "label": "Trades", "time": "created_at", "symbol": "symbol", "source": warehouse.trades_for,
        "fields": ["created_at", "symbol", "side", "volume", "entry_price", "stop_loss", "ticket", "mode"],
        "headers": ["Time (UTC)", "Symbol", "Side", "Volume", "Entry", "Stop", "Ticket", "Mode"],
    },
    "snapshots": {
        "label": "Account snapshots", "time": "created_at", "symbol": None, "source": warehouse.snapshots_for,
        "fields": ["created_at", "account__label", "balance", "equity", "open_positions"],
        "headers": ["Time (UTC)", "Account", "Balance", "Equity", "Open positions"],
    },
    "bars": {
        "label": "Price bars", "time": "time", "symbol": "symbol", "source": lambda user: PriceBar.objects.all(),
        "fields": ["time", "symbol", "timeframe", "open", "high", "low", "close"],
        "headers": ["Open time (UTC)", "Symbol", "TF", "Open", "High", "Low", "Close"],
    },
}


def _params(request):
    table = request.GET.get("table", "signals")
    if table not in TABLES:
        table = "signals"
    symbol = (request.GET.get("symbol") or "").strip().upper()[:30]
    try:
        days = min(max(int(request.GET.get("days", 30)), 1), 365)
    except ValueError:
        days = 30
    return table, symbol, days


def _query(user, table, symbol, days):
    cfg = TABLES[table]
    qs = cfg["source"](user)
    if symbol and cfg["symbol"]:
        qs = qs.filter(**{cfg["symbol"]: symbol})
    qs = qs.filter(**{cfg["time"] + "__gte": timezone.now() - timedelta(days=days)})
    return cfg, qs.order_by("-" + cfg["time"]).values_list(*cfg["fields"])


def _fmt(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:.6g}"
    return "-" if value is None else value


@require_role("regular")
def warehouse_overview(request):
    return render(request, "core/warehouse.html", {"stats": warehouse.table_stats(request.user)})


@require_role("regular")
def explorer(request):
    table, symbol, days = _params(request)
    cfg, qs = _query(request.user, table, symbol, days)
    return render(request, "core/explorer.html", {
        "tables": [(k, v["label"]) for k, v in TABLES.items()],
        "table": table, "symbol": symbol, "days": days,
        "headers": cfg["headers"], "rows": [[_fmt(v) for v in r] for r in qs[:100]],
        "total": qs.count(),
    })


@require_role("vip")
def mining(request):
    signals = warehouse.signals_for(request.user)
    return render(request, "core/mining.html", {
        "rows": warehouse.hit_rates(signals),
        "overall": warehouse.overall_hit_rate(signals),
        "min_n": warehouse.MIN_SIGNALS_FOR_VERDICT,
    })


@require_role("vvip")
def export_csv(request, table):
    if table not in TABLES:
        raise Http404
    _, symbol, days = _params(request)
    cfg, qs = _query(request.user, table, symbol, days)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{table}.csv"'
    writer = csv.writer(response)
    writer.writerow(cfg["headers"])
    for row in qs[:50000]:
        writer.writerow([v.isoformat() if isinstance(v, datetime) else v for v in row])
    return response
