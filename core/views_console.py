"""Admin console on the site itself, for the everyday jobs otherwise done in Django admin."""
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import require_role
from accounts.models import User
from core import notices
from core.models import Announcement, ErrorLog
from trading import results
from billing.models import Plan, Subscription, grant_subscription
from trading.modelinfo import MODEL_INFO
from trading.models import BrokerAccount, Signal, Trade, WatchedSymbol

TABS = ("overview", "trades", "signals", "symbols", "users", "plans", "messages")
TIMEFRAMES = ("M1", "M5", "M15", "M30", "H1", "H4", "D1")


@require_role("admin")
def console(request, tab="overview"):
    tab = tab if tab in TABS else "overview"
    rows = {"trades": Trade.objects.select_related("account__user"), "signals": Signal.objects.select_related("account__user"),
            "overview": Trade.objects.select_related("account__user"), "plans": Plan.objects.all(), "messages": Announcement.objects.all(), "symbols": WatchedSymbol.objects.all(), "users": User.objects.order_by("-date_joined")}[tab]
    stats = [("Members", User.objects.count()), ("Broker accounts", BrokerAccount.objects.count()),
             ("Trades", Trade.objects.count()), ("Signals", Signal.objects.count()), ("Errors logged", ErrorLog.objects.count())]
    today = timezone.localdate()
    days = [today - timedelta(days=n) for n in range(13, -1, -1)]
    counts = [Trade.objects.filter(created_at__date=d).count() for d in days]
    chart = [(d, c, round(100 * c / max(max(counts), 1))) for d, c in zip(days, counts)]
    split = [(k, Signal.objects.filter(direction=k).count()) for k in ("buy", "sell", "hold")]
    totals = results.summary(Trade.objects.all())
    stats += [("Open trades", Trade.objects.filter(closed_at__isnull=True).count()), ("Net result", f"{totals['net']:+.2f}"),
              ("Win rate", f"{totals['win_rate']:.0f}%")]
    return render(request, "core/console.html", {
        "tab": tab, "tabs": TABS, "stats": stats, "page_obj": Paginator(rows, 25).get_page(request.GET.get("page")),
        "models": MODEL_INFO, "plans": Plan.objects.all(), "members": User.objects.filter(is_active=True).order_by("username"), "chart": chart, "split": split, "errors": ErrorLog.objects.all()[:5],
        "live_on": settings.ALLOW_LIVE_TRADING, "timeframes": TIMEFRAMES})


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


@require_role("admin")
@require_POST
def plan_save(request, pk):
    plan = get_object_or_404(Plan, pk=pk)
    price, days, role = request.POST.get("price", ""), request.POST.get("days", ""), request.POST.get("role")
    if price.isdigit() and days.isdigit() and 0 < int(days) <= 3650 and int(price) > 0 and role in Plan.PlanRole.values:
        plan.price_kes, plan.duration_days, plan.role = int(price), int(days), role
        plan.is_active = request.POST.get("active") == "on"
        plan.save()
        messages.success(request, f"{plan.name} updated.")
    else:
        messages.error(request, "Enter a price and a number of days above zero.")
    return redirect("core:console_tab", tab="plans")


@require_role("admin")
@require_POST
def plan_assign(request):
    """Grant or end a plan for one member or everyone. It takes effect immediately."""
    who, action = request.POST.get("user", ""), request.POST.get("action")
    if who != "all" and not who.isdigit():
        messages.error(request, "Choose a member.")
        return redirect("core:console_tab", tab="plans")
    users = User.objects.filter(is_active=True) if who == "all" else User.objects.filter(pk=who)
    if action == "end":
        now = timezone.now()
        done = Subscription.objects.filter(user__in=users, expires_at__gt=now, source="admin").update(expires_at=now)
        messages.success(request, f"Ended {done} admin-granted subscription(s). Paid ones are unchanged.")
    elif action == "grant" and request.POST.get("plan", "").isdigit():
        plan = get_object_or_404(Plan, pk=request.POST["plan"])
        for user in users:
            grant_subscription(user, plan, source="admin")
        messages.success(request, f"{plan.name} is now active for {len(users)} member(s).")
    return redirect("core:console_tab", tab="plans")


@login_required
def notifications(request):
    return render(request, "core/notifications.html", {"notices": notices.for_user(request.user)})


@require_role("admin")
@require_POST
def announce(request):
    title, body = request.POST.get("title", "").strip()[:100], request.POST.get("body", "").strip()[:500]
    if request.POST.get("delete", "").isdigit():
        Announcement.objects.filter(pk=request.POST["delete"]).delete()
    elif title and body:
        Announcement.objects.create(title=title, body=body)
        messages.success(request, "Announcement published.")
    return redirect("core:console_tab", tab="messages")
