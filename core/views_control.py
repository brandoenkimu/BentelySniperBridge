import re
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import require_role

from . import sessions
from .models import ControlJob, UserSession, WorkerState

SYMBOL = re.compile(r"^[A-Za-z0-9._#-]{1,30}$")
TIMEFRAMES = ("M5", "M15", "M30", "H1", "H4", "D1")
INTERVALS = (30, 60, 120, 300)


@login_required
def my_sessions(request):
    everyone = request.user.is_admin_role and request.GET.get("all") == "1"
    rows = UserSession.objects.select_related("user")
    rows = rows if everyone else rows.filter(user=request.user)
    return render(request, "core/sessions.html", {"rows": rows[:100], "everyone": everyone,
                                                   "current": request.session.session_key})


@login_required
@require_POST
def end_session(request):
    rows = UserSession.objects.all() if request.user.is_admin_role else UserSession.objects.filter(user=request.user)
    pk = request.POST.get("pk", "")
    if pk == "others":
        rows = rows.filter(user=request.user).exclude(session_key=request.session.session_key)
    elif pk.isdigit():
        rows = rows.filter(pk=pk)
    else:
        rows = rows.none()
    messages.success(request, f"Signed out {sessions.end(list(rows))} session(s). Your agent, EA and alerts keep running.")
    return redirect("core:sessions")


@require_role("admin")
def control(request):
    worker = WorkerState.objects.first()
    return render(request, "core/control.html", {
        "worker": worker, "online": bool(worker and timezone.now() - worker.last_seen < timedelta(seconds=30)),
        "symbols": worker.symbols.split(",") if worker and worker.symbols else [],
        "jobs": ControlJob.objects.all()[:15], "timeframes": TIMEFRAMES, "intervals": INTERVALS})


@require_role("admin")
@require_POST
def control_action(request):
    stop = request.POST.get("stop", "")
    if stop.isdigit():
        ControlJob.objects.filter(pk=stop, status="queued").update(status="stopped")
        ControlJob.objects.filter(pk=stop, status="running").update(status="stopping")
        return redirect("core:control")
    kind, symbol = request.POST.get("kind"), request.POST.get("symbol", "").strip()
    timeframe, interval = request.POST.get("timeframe", ""), request.POST.get("interval", "60")
    if (kind not in ("train", "agent", "voter") or (symbol and not SYMBOL.match(symbol))
            or (timeframe and timeframe not in TIMEFRAMES) or not interval.isdigit() or int(interval) not in INTERVALS):
        messages.error(request, "Check the selections.")
    elif kind == "voter" and not symbol:
        messages.error(request, "Choose a symbol for the voter.")
    elif kind != "train" and ControlJob.objects.filter(kind=kind, symbol=symbol if kind == "voter" else "",
                                                       status__in=("queued", "running")).exists():
        messages.error(request, "That is already running. Stop it first.")
    else:
        ControlJob.objects.create(kind=kind, symbol="" if kind == "agent" else symbol, interval=int(interval),
                                  timeframe=(timeframe or "M5") if kind == "train" else "")
        messages.success(request, "Queued. The worker picks it up within a few seconds.")
    return redirect("core:control")
