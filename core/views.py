from trading import results
import csv
from trading.entitlements import allowed_models
from trading.modelinfo import MODEL_INFO
from trading.models import ModelRun
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db.models import Avg, Count
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import ACCOUNT_LIMITS, ROLE_RANK, require_role, user_rank
from trading import warehouse
from trading.models import Trade, WatchedSymbol

from .content import MEMBER_PAGES, PAGES
from .features import grouped_features
from .forms import ContactForm
from .models import ContactMessage, Subscriber


# ---------- Public pages ----------

def landing(request):
    return render(request, "core/landing.html")


def info_page(request, slug):
    page = PAGES.get(slug)
    if page is None:
        raise Http404
    return render(request, "core/page.html", {"page": page})


def risk_calculator(request):
    return render(request, "core/risk_calculator.html")


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        if not data.get("website"):  # honeypot field left empty by real people
            ContactMessage.objects.create(name=data["name"], email=data["email"], subject=data["subject"], message=data["message"])
        messages.success(request, "Thanks. Your message was sent.")
        return redirect("core:contact")
    return render(request, "core/contact.html", {"form": form})


@require_POST
def subscribe(request):
    email = (request.POST.get("email") or "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, "Please enter a valid email address.")
    else:
        Subscriber.objects.get_or_create(email=email)
        messages.success(request, "You're on the list for research notes.")
    return redirect(request.META.get("HTTP_REFERER") or "core:landing")


# ---------- Members: every signed-in role ----------

def _onboarding(user, accounts):
    """The setup checklist: what is done and what to do next. Hidden once everything is done."""
    steps = [
        {"title": "Create your account", "text": "You are in.", "done": True},
        {"title": "Choose a plan", "text": "Pay with M-Pesa. Unlocks models, your agent and Telegram alerts.", "done": user.has_paid_access,
         "url": reverse("billing:pricing"), "cta": "See plans"},
        {"title": "Connect Telegram", "text": "One tap. No codes to copy.", "done": bool(user.telegram_chat_id),
         "url": reverse("core:profile") + "#telegram", "cta": "Connect"},
        {"title": "Add your trading account", "text": "Just the account number. Never a password.", "done": bool(accounts),
         "url": reverse("core:brokers"), "cta": "Add account"},
        {"title": "Download and start your agent", "text": "Pre-filled. Double-click start.bat.", "done": any(a.last_seen for a in accounts),
         "url": reverse("core:downloads") if user.has_paid_access else reverse("billing:pricing"), "cta": "Download"},
    ]
    done = sum(1 for step in steps if step["done"])
    return {"steps": steps, "done": done, "total": len(steps), "percent": round(100 * done / len(steps)), "complete": done == len(steps)}


def service_worker(request):
    """Some browsers keep asking for /sw.js left over from other sites on localhost. Answer with a worker that removes itself."""
    return HttpResponse("self.addEventListener('install',()=>self.skipWaiting());self.addEventListener('activate',e=>e.waitUntil(self.registration.unregister()));",
                        content_type="application/javascript")


@login_required
def dashboard(request):
    user = request.user
    signals = warehouse.signals_for(user)
    accounts = list(warehouse.accounts_for(user).select_related("user")[:12])
    selected = None
    if accounts:
        wanted = request.GET.get("account")
        selected = next((a for a in accounts if str(a.pk) == wanted), None) or next((a for a in accounts if a.status == "online"), accounts[0])
    stats = warehouse.table_stats(user)
    overall = warehouse.overall_hit_rate(signals)
    week_ago = timezone.now() - timedelta(days=7)
    chart = {
        "daily": warehouse.daily_counts(signals),
        "mix": {d: signals.filter(direction=d).count() for d in ("buy", "sell", "hold")},
        "equity": warehouse.equity_series(selected),
        "account": selected.label if selected else "",
    }
    board = []
    for name in allowed_models(user):
        best = (ModelRun.objects.filter(model=name, signals__gte=200).exclude(source="synthetic")
                .order_by("-hit_rate").first())
        board.append((MODEL_INFO[name]["label"], best))
    board.sort(key=lambda row: -(row[1].hit_rate or 0) if row[1] else 0)
    return render(request, "core/dashboard.html", {
        "model_board": board,
        "accounts": accounts,
        "selected": selected,
        "accounts_online": sum(1 for a in accounts if a.status == "online"),
        "account_limit": ACCOUNT_LIMITS.get(user.effective_role, 1),
        "onboarding": _onboarding(user, accounts),
        "signals_7d": signals.filter(created_at__gte=week_ago).count(),
        "recent": list(signals[:8]),
        "overall": overall,
        "stats": stats,
        "rows_total": sum(s["rows"] for s in stats),
        "mining": warehouse.hit_rates(signals)[:5] if user.is_vip_or_above else [],
        "recent_trades": list(warehouse.trades_for(user)[:5]) if user.is_vip_or_above else [],
        "feature_groups": grouped_features(user),
        "chart": chart,
    })


@login_required
def signals(request):
    rank = user_rank(request.user)
    qs = warehouse.signals_for(request.user)
    symbol = (request.GET.get("symbol") or "").strip().upper()
    symbols = []
    if rank >= ROLE_RANK["regular"]:
        symbols = sorted(qs.order_by().values_list("symbol", flat=True).distinct())
        if symbol:
            qs = qs.filter(symbol=symbol)
        limit = 100
    else:
        limit = 10
    return render(request, "core/signals.html", {
        "signals": qs[:limit], "symbols": symbols, "symbol": symbol,
        "limited": rank < ROLE_RANK["regular"], "limit": limit,
    })


# ---------- Members: higher roles ----------

@require_role("regular")
def setup_guide(request):
    return render(request, "core/page.html", {"page": MEMBER_PAGES["setup-guide"], "member": True})


@require_role("vip")
def performance(request):
    qs = warehouse.signals_for(request.user)
    return render(request, "core/performance.html", {
        "total_signals": qs.count(),
        "total_trades": warehouse.trades_for(request.user).count(),
        "result": results.summary(warehouse.trades_for(request.user)),
        "by_direction": list(qs.order_by().values("direction").annotate(n=Count("id")).order_by("-n")),
        "by_symbol": list(qs.order_by().values("symbol").annotate(n=Count("id"), avg_p=Avg("probability_up")).order_by("-n")[:10]),
    })


@require_role("vip")
def trade_log(request):
    rows = [
        [t.created_at.strftime("%Y-%m-%d %H:%M"), t.symbol, t.side.upper(), f"{t.volume:.2f}",
         f"{t.entry_price:.5f}", f"{t.stop_loss:.5f}", t.ticket, t.mode,
         "Open" if not t.closed_at else f"{t.profit or 0:+.2f}", t.close_reason or "-"]
        for t in warehouse.trades_for(request.user)[:50]
    ]
    return render(request, "core/table.html", {
        "title": "Trade log",
        "intro": "Executions recorded by the platform. Past results do not predict future results.",
        "headers": ["Time (UTC)", "Symbol", "Side", "Volume", "Entry", "Stop", "Ticket", "Mode", "Result", "Closed by"],
        "rows": rows,
    })


@require_role("vip")
def watchlist(request):
    rows = [[w.symbol, w.timeframe, "On" if w.enabled else "Off"] for w in WatchedSymbol.objects.all()[:300]]
    return render(request, "core/table.html", {
        "title": "Watchlist",
        "intro": "Symbols and timeframes the bridge scores. Administrators enable them in the Django admin.",
        "headers": ["Symbol", "Timeframe", "Status"],
        "rows": rows,
    })


@require_role("vvip")
def research_lab(request):
    return render(request, "core/page.html", {"page": MEMBER_PAGES["research-lab"], "member": True})


@require_role("vvip")
def signals_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="signals.csv"'
    writer = csv.writer(response)
    writer.writerow(["time_utc", "symbol", "timeframe", "direction", "probability_up", "price", "hit", "outcome_return"])
    for s in warehouse.signals_for(request.user)[:5000]:
        writer.writerow([s.created_at.isoformat(), s.symbol, s.timeframe, s.direction, f"{s.probability_up:.4f}", s.price, s.hit, s.outcome_return])
    return response


# ---------- Admin ----------

@require_role("admin")
def admin_overview(request):
    from billing.models import Payment, Subscription
    from trading.models import BrokerAccount, Signal

    from .models import ErrorLog

    rows = [
        ["Users", User.objects.count()],
        ["Broker accounts", BrokerAccount.objects.count()],
        ["Signals recorded", Signal.objects.count()],
        ["Trades recorded", Trade.objects.count()],
        ["Watched symbols enabled", WatchedSymbol.objects.filter(enabled=True).count()],
        ["Newsletter subscribers", Subscriber.objects.count()],
        ["Contact messages (unhandled)", ContactMessage.objects.filter(handled=False).count()],
        ["Active paid subscriptions", Subscription.objects.filter(expires_at__gt=timezone.now()).count()],
        ["Successful payments", Payment.objects.filter(status="success").count()],
        ["Open errors", ErrorLog.objects.filter(resolved=False).count()],
    ]
    return render(request, "core/table.html", {
        "title": "Admin overview",
        "intro": "Platform totals. Manage models and messages in the Django admin.",
        "headers": ["Metric", "Value"],
        "rows": rows,
    })


@require_role("admin")
def manage_users(request):
    users = User.objects.order_by("-date_joined")[:200]
    return render(request, "core/manage_users.html", {"users": users, "roles": User.Role.choices})


@require_role("admin")
@require_POST
def set_role(request, user_id):
    target = get_object_or_404(User, pk=user_id)
    role = request.POST.get("role")
    if role not in User.Role.values:
        messages.error(request, "Unknown role.")
    elif target.pk == request.user.pk:
        messages.error(request, "You cannot change your own role.")
    else:
        target.role = role
        target.save(update_fields=["role"])
        messages.success(request, f"{target.username} is now {target.get_role_display()}.")
    return redirect("core:manage_users")
