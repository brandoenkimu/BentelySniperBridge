"""Admin console on the site itself, for the everyday jobs otherwise done in Django admin."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import require_role
from accounts.models import User
from core.models import ErrorLog
from trading.modelinfo import MODEL_INFO
from trading.models import BrokerAccount, Signal, Trade, WatchedSymbol

TABS = ("trades", "signals", "symbols", "users")
TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")


@require_role("admin")
def console(request, tab="trades"):
    tab = tab if tab in TABS else "trades"
    rows = {"trades": Trade.objects.select_related("account__user"), "signals": Signal.objects.select_related("account__user"),
            "symbols": WatchedSymbol.objects.all(), "users": User.objects.order_by("-date_joined")}[tab]
    stats = [("Members", User.objects.count()), ("Broker accounts", BrokerAccount.objects.count()),
             ("Trades", Trade.objects.count()), ("Signals", Signal.objects.count()), ("Errors logged", ErrorLog.objects.count())]
    return render(request, "core/console.html", {
        "tab": tab, "tabs": TABS, "stats": stats, "page_obj": Paginator(rows, 25).get_page(request.GET.get("page")),
        "models": MODEL_INFO, "timeframes": TIMEFRAMES})


@require_role("admin")
@require_POST
def symbol_save(request):
    action, pk = request.POST.get("action"), request.POST.get("pk", "")
    if action == "add":
        symbol = request.POST.get("symbol", "").strip()[:30]
        timeframe, model = request.POST.get("timeframe"), request.POST.get("model")
        if symbol and timeframe in TIMEFRAMES and model in MODEL_INFO:
            WatchedSymbol.objects.update_or_create(symbol=symbol, timeframe=timeframe, defaults={"model": model, "enabled": True})
            messages.success(request, f"{symbol} {timeframe} saved.")
        else:
            messages.error(request, "Enter a symbol, timeframe and model.")
    elif pk.isdigit():
        row = get_object_or_404(WatchedSymbol, pk=pk)
        if action == "delete":
            row.delete()
        elif action == "toggle":
            row.enabled = not row.enabled
            row.save(update_fields=["enabled"])
    return redirect("core:console_tab", tab="symbols")


@require_role("admin")
@require_POST
def user_toggle(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    if target == request.user or target.is_superuser:
        messages.error(request, "That account cannot be disabled here.")
    else:
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
    return redirect("core:console_tab", tab="users")
