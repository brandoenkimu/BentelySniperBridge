"""JSON API used by the bridge agent that runs on a user's own machine.

Every call carries `Authorization: Bearer <connection token>`. Tokens are stored
hashed. Live trades are accepted only when ALLOW_LIVE_TRADING=1.
"""
import json
import math
import re
from datetime import datetime, timedelta, timezone as dt_timezone
from functools import wraps

from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from . import headlines, warehouse
from .entitlements import allowed_models, resolve_model
from .models import BrokerAccount, EquitySnapshot, PriceBar, Signal, Trade, WatchedSymbol
from core.errors import record_error
from telegram_bot import menu
from telegram_bot.notify import notify_user

TIMEFRAMES = {"M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1", "MN1"}
SYMBOL_RE = re.compile(r"^[A-Za-z0-9._#-]{1,30}$")
MAX_BARS = 500


class ApiError(Exception):
    pass


def _number(body, key, *, required=True, low=None, high=None):
    value = body.get(key)
    if value is None or isinstance(value, bool):
        if required:
            raise ApiError(f"'{key}' is required and must be a number")
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ApiError(f"'{key}' must be a number")
    if not math.isfinite(number):
        raise ApiError(f"'{key}' must be finite")
    if low is not None and number < low:
        raise ApiError(f"'{key}' must be at least {low}")
    if high is not None and number > high:
        raise ApiError(f"'{key}' must be at most {high}")
    return number


def _symbol(body):
    value = str(body.get("symbol", ""))
    if not SYMBOL_RE.match(value):
        raise ApiError("invalid 'symbol'")
    return value


def _timeframe(body):
    value = str(body.get("timeframe", "")).upper()
    if value not in TIMEFRAMES:
        raise ApiError("'timeframe' must be one of " + ", ".join(sorted(TIMEFRAMES)))
    return value


def _time(value, key="time"):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return datetime.fromtimestamp(value, tz=dt_timezone.utc)
    if isinstance(value, str):
        parsed = parse_datetime(value)
        if parsed is not None:
            return parsed if timezone.is_aware(parsed) else parsed.replace(tzinfo=dt_timezone.utc)
    raise ApiError(f"'{key}' must be epoch seconds or an ISO 8601 time")


def token_api(methods):
    def decorator(view):
        @csrf_exempt
        @require_http_methods(methods)
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            header = request.headers.get("Authorization", "")
            if not header.startswith("Bearer "):
                return JsonResponse({"error": "missing bearer token"}, status=401)
            account = BrokerAccount.authenticate(header[7:].strip())
            if account is None:
                return JsonResponse({"error": "invalid token"}, status=401)
            account.last_seen = timezone.now()
            account.save(update_fields=["last_seen"])
            if not account.user.has_paid_access:
                return JsonResponse({"error": "A paid plan is needed to use the agent. See the Pricing page on the website."}, status=402)
            try:
                body = {}
                if request.method == "POST":
                    body = json.loads(request.body or b"{}")
                    if not isinstance(body, dict):
                        raise ApiError("JSON object expected")
                return view(request, account, body)
            except json.JSONDecodeError:
                return JsonResponse({"error": "invalid JSON"}, status=400)
            except ApiError as exc:
                return JsonResponse({"error": str(exc)}, status=400)

        return wrapper

    return decorator


@token_api(["GET"])
def config(request, account, body):
    return JsonResponse({
        "account": account.label,
        "demo_only": not settings.ALLOW_LIVE_TRADING,
        "symbols": [
            {"symbol": w.symbol, "timeframe": w.timeframe, "model": resolve_model(account.user, w.model)}
            for w in WatchedSymbol.objects.filter(enabled=True)
        ],
        "models_allowed": allowed_models(account.user),
        "risk": {
            "risk_per_trade": settings.RISK_PER_TRADE,
            "max_daily_loss_pct": settings.MAX_DAILY_LOSS_PCT,
            "max_open_positions": settings.MAX_OPEN_POSITIONS,
            "confidence_threshold": settings.SIGNAL_CONFIDENCE_THRESHOLD,
        },
        "server_time": timezone.now().isoformat(),
    })


@token_api(["POST"])
def heartbeat(request, account, body):
    return JsonResponse({"ok": True, "server_time": timezone.now().isoformat()})


@token_api(["POST"])
def snapshot(request, account, body):
    balance = _number(body, "balance", low=0)
    equity = _number(body, "equity")
    margin_free = _number(body, "margin_free", required=False)
    positions = int(_number(body, "open_positions", required=False, low=0) or 0)
    leverage = _number(body, "leverage", required=False, low=0)
    EquitySnapshot.objects.create(account=account, balance=balance, equity=equity, margin_free=margin_free, open_positions=positions)
    account.balance, account.equity, account.open_positions = balance, equity, positions
    fields = ["balance", "equity", "open_positions"]
    if leverage:
        account.leverage = int(leverage)
        fields.append("leverage")
    currency = str(body.get("currency", "")).strip().upper()[:8]
    if currency:
        account.currency = currency
        fields.append("currency")
    if isinstance(body.get("demo"), bool):
        account.kind = BrokerAccount.Kind.DEMO if body["demo"] else BrokerAccount.Kind.LIVE
        fields.append("kind")
    tickets = body.get("tickets")
    if isinstance(tickets, list) and all(isinstance(t, int) for t in tickets):
        # Anything recorded as open that MT5 no longer holds was closed while nobody was reporting
        (Trade.objects.filter(account=account, closed_at__isnull=True, created_at__lt=timezone.now() - timedelta(minutes=2))
         .exclude(ticket__in=tickets).update(closed_at=timezone.now(), close_reason="Closed, result not reported"))
    account.save(update_fields=fields)
    return JsonResponse({"ok": True}, status=201)


@token_api(["POST"])
def bars(request, account, body):
    symbol, timeframe = _symbol(body), _timeframe(body)
    items = body.get("bars")
    if not isinstance(items, list) or not 1 <= len(items) <= MAX_BARS:
        raise ApiError(f"'bars' must be a list of 1 to {MAX_BARS} items")
    rows = {}
    for item in items:
        if not isinstance(item, dict):
            raise ApiError("each bar must be an object")
        when = _time(item.get("time"))
        rows[when] = PriceBar(symbol=symbol, timeframe=timeframe, time=when, open=_number(item, "open"),
                              high=_number(item, "high"), low=_number(item, "low"), close=_number(item, "close"),
                              volume=_number(item, "volume", required=False) or 0.0)
    # One statement for the whole batch: a row at a time took longer than the agent waits
    PriceBar.objects.bulk_create(rows.values(), update_conflicts=True, unique_fields=["symbol", "timeframe", "time"],
                                 update_fields=["open", "high", "low", "close", "volume"])
    saved = len(items)
    scored = warehouse.evaluate_signals(symbol, timeframe)
    return JsonResponse({"ok": True, "saved": saved, "signals_scored": scored}, status=201)


@token_api(["POST"])
def signals(request, account, body):
    direction = str(body.get("direction", "")).lower()
    if direction not in {"buy", "sell", "hold"}:
        raise ApiError("'direction' must be buy, sell or hold")
    bar_time = _time(body["bar_time"], "bar_time") if body.get("bar_time") is not None else None
    signal = Signal.objects.create(
        account=account, symbol=_symbol(body), timeframe=_timeframe(body), direction=direction,
        probability_up=_number(body, "probability_up", low=0, high=1),
        price=_number(body, "price", low=0), bar_time=bar_time, model=str(body.get("model", ""))[:40],
        reason=str(body.get("reason", ""))[:300],
    )
    before = (Signal.objects.filter(account=account, symbol=signal.symbol, timeframe=signal.timeframe)
              .exclude(pk=signal.pk).order_by("-created_at").values_list("direction", flat=True).first())
    if direction != "hold" or before in ("buy", "sell"):  # also say when a buy or sell drops back to hold
        label = direction.upper() if direction != "hold" else f"HOLD (was {before.upper()})"
        _alert(account.user, f"{menu.category(signal.timeframe)} | {signal.symbol} {signal.timeframe}: {label} at {signal.price:g} "
                             f"(P(up) {signal.probability_up:.2f}). {signal.reason + '. ' if signal.model == 'EA setup vote' else ''}"
                             f"Model output, not advice.", "signal")
    return JsonResponse({"ok": True, "id": signal.pk}, status=201)


@token_api(["POST"])
def trades(request, account, body):
    mode = str(body.get("mode", "demo"))
    if mode != "demo" and not (mode == "live" and settings.ALLOW_LIVE_TRADING):
        raise ApiError("only demo trades are accepted")
    side = str(body.get("side", "")).lower()
    if side not in {"buy", "sell"}:
        raise ApiError("'side' must be buy or sell")
    signal = (Signal.objects.filter(account=account, symbol=_symbol(body), direction=side,
                                    created_at__gte=timezone.now() - timedelta(minutes=15)).order_by("-created_at").first())
    why = [str(body.get("reason", ""))[:80], f"Models: {signal.reason}" if signal and signal.reason else "No matching model signal"]
    trade = Trade.objects.create(
        signal=signal, reason=". ".join(w for w in why if w)[:400],
        account=account, symbol=_symbol(body), side=side,
        volume=_number(body, "volume", low=0), entry_price=_number(body, "entry_price", low=0),
        stop_loss=_number(body, "stop_loss", low=0), ticket=int(_number(body, "ticket", low=0)), mode=mode,
    )
    if not body.get("quiet"):  # the EA sends one combined message instead
        _alert(account.user, f"{mode.title()} order {trade.side.upper()} {trade.volume} {trade.symbol}, stop {trade.stop_loss:.5f}, ticket {trade.ticket}.", "trade")
    return JsonResponse({"ok": True, "id": trade.pk}, status=201)


@token_api(["POST"])
def events(request, account, body):
    """One ready-made trade message from the EA (entry summary or close result)."""
    message = str(body.get("message", "")).strip()[:400]
    if not message:
        raise ApiError("'message' is required")
    _alert(account.user, message, "trade")
    return JsonResponse({"ok": True}, status=201)


@token_api(["POST"])
def closes(request, account, body):
    """A closing deal reported by the EA. Partial closes add up until the position is gone."""
    trade = Trade.objects.filter(account=account, ticket=int(_number(body, "ticket", low=0))).first()
    if not trade:
        return JsonResponse({"ok": False, "detail": "unknown ticket"}, status=201)
    trade.profit = (trade.profit or 0) + _number(body, "profit")
    trade.close_reason = str(body.get("reason", ""))[:80]
    if not body.get("open"):
        trade.closed_at = timezone.now()
    trade.save(update_fields=["profit", "close_reason", "closed_at"])
    return JsonResponse({"ok": True}, status=201)


def _alert(user, text, kind):
    try:
        notify_user(user, text, kind)
    except Exception as exc:  # noqa: BLE001  (an alert problem must never fail the upload)
        record_error("telegram", exc=exc)


@token_api(["POST"])
def errors(request, account, body):
    """The agent reports a problem so administrators can see it in the error tracker."""
    message = str(body.get("message", ""))[:400]
    if not message:
        raise ApiError("'message' is required")
    record_error("agent", f"{account.label}: {message} ({str(body.get('where', ''))[:60]})")
    return JsonResponse({"ok": True}, status=201)


@token_api(["GET"])
def ea_feed(request, account, body):
    """Plain key=value lines for the MT5 Expert Advisor. A 402 here means no active plan."""
    symbol = str(request.GET.get("symbol", ""))
    if not SYMBOL_RE.match(symbol):
        raise ApiError("invalid 'symbol'")
    tf_filter = {"timeframe": request.GET["tf"]} if request.GET.get("tf") else {}
    if account.user.is_admin_role:  # an admin's new chart symbol is added to the watch list once
        tf = str(request.GET.get("tf", "M1"))
        if not WatchedSymbol.objects.filter(symbol=symbol, timeframe=tf).exists():
            WatchedSymbol.objects.create(symbol=symbol, timeframe=tf if tf in ("M1", "M5", "M15", "M30", "H1", "H4", "D1") else "M1", enabled=True)
    signal = warehouse.signals_for(account.user).filter(symbol=symbol, **tf_filter).order_by("-created_at").first()
    watched = WatchedSymbol.objects.filter(symbol=symbol, enabled=True, **tf_filter).first()
    news = headlines.for_symbol(symbol)
    risk = any(level == "H" and age <= 1800 for level, age, _ in news)
    headline = news[0][2] if news else "none"
    lines = {
        "signal": signal.direction if signal else "none",
        "p_up": f"{signal.probability_up:.2f}" if signal else "0",
        "age": int((timezone.now() - signal.created_at).total_seconds() // 60) if signal else 9999,
        "model": (signal.model if signal and signal.model else
                  resolve_model(account.user, watched.model) if watched else "symbol not watched"),
        "risk": int(risk),
        "headline": headline[:120],
    }
    for i, (level, age, text) in enumerate(news):
        lines[f"n{i}"] = f"{level}|{age}|{text[:110]}"
    return HttpResponse("".join(f"{k}={v}\n" for k, v in lines.items()), content_type="text/plain; charset=utf-8")
