"""Coloured buttons and the signal lists behind them."""
from django.utils import timezone

from trading import results, warehouse
from trading.models import Trade

GROUPS = {"scalp": ("Scalping", ("M1", "M5")), "intraday": ("Intraday", ("M15", "M30", "H1")),
          "swing": ("Swing", ("H4",)), "position": ("Position", ("D1", "W1"))}


def _button(text, data, style):
    return {"text": text, "callback_data": data, "style": style}


def keyboard():
    return [[_button("\u26a1 Scalping", "scalp", "primary"), _button("\U0001F4C8 Intraday", "intraday", "primary")],
            [_button("\U0001F30A Swing", "swing", "primary"), _button("\U0001F3DB Position", "position", "primary")],
            [_button("\U0001F3AF Latest setups", "setups", "danger"), _button("\U0001F4B0 Results", "results", "danger")],
            [_button("\U0001F7E2 Open trades", "open", "success"), _button("\U0001F464 My plan", "plan", "success")]]


def category(timeframe):
    return next((name for name, frames in GROUPS.values() if timeframe in frames), "Signal")


def signals_text(user, key):
    name, frames = GROUPS[key]
    latest = {}
    for s in warehouse.signals_for(user).filter(timeframe__in=frames).order_by("-created_at")[:200]:
        latest.setdefault((s.symbol, s.timeframe), s)
    if not latest:
        return f"No {name.lower()} signals yet. Add {', '.join(frames)} symbols and keep the agent running."
    icons = {"buy": "\U0001F7E2 BUY", "sell": "\U0001F534 SELL", "hold": "\u23f8 HOLD"}
    rows = [f"{icons[s.direction]}  {s.symbol} {s.timeframe}  @ {s.price:g}  p_up {s.probability_up:.2f}  "
            f"({int((timezone.now() - s.created_at).total_seconds() // 60)}m ago)" for s in list(latest.values())[:12]]
    return f"{name} signals (model output, not advice):\n" + "\n".join(rows)


def setups_text(user):
    rows = warehouse.signals_for(user).filter(model="EA setup vote").order_by("-created_at")[:5]
    if not rows:
        return "No setups yet. The EA posts one when price reacts at an external high or low."
    return "Latest setups:\n\n" + "\n\n".join(f"{s.direction.upper()} {s.symbol} {s.timeframe} ({s.created_at:%d %b %H:%M} UTC)\n{s.reason}"
                                             for s in rows)


def results_text(user):
    r = results.summary(warehouse.trades_for(user))
    if not r["closed"]:
        return "No closed trades recorded yet."
    return f"Closed trades: {r['closed']}\nNet result: {r['net']:+.2f}\nWin rate: {r['win_rate']:.0f}%"


def open_text(user):
    trades = Trade.objects.filter(account__user=user, closed_at__isnull=True)[:10]
    if not trades:
        return "No trades are open."
    return "Holding:\n" + "\n".join(f"{t.side.upper()} {t.volume} {t.symbol} from {t.entry_price:g}, stop at entry "
                                     f"{t.stop_loss:g} ({t.mode})" for t in trades)
