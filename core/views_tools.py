from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import ROLE_LABELS, ROLE_RANK, require_role, user_rank
from trading.modelinfo import MODEL_INFO
from trading.models import BrokerAccount, ModelRun

from .agent_package import build_agent_zip
from .errors import record_error  # noqa: F401  (re-exported for convenience)
from .models import ErrorLog


@require_role("regular")
def downloads(request):
    return render(request, "core/downloads.html", {"accounts": BrokerAccount.objects.filter(user=request.user)})


@require_role("regular")
@require_POST
def agent_download(request, pk):
    account = get_object_or_404(BrokerAccount, pk=pk, user=request.user)
    token = account.rotate_token()  # a fresh token goes into this download; any earlier agent stops working
    site = settings.SITE_URL or request.build_absolute_uri("/").rstrip("/")
    response = HttpResponse(build_agent_zip(account, token, site), content_type="application/zip")
    safe = "".join(c if c.isalnum() else "-" for c in account.label)[:30] or "account"
    response["Content-Disposition"] = f'attachment; filename="BentelyAgent-{safe}.zip"'
    return response


@require_role("regular")
def models_page(request):
    rank = user_rank(request.user)
    catalog = [dict(key=k, **v, unlocked=rank >= ROLE_RANK[v["min_role"]], min_label=ROLE_LABELS[v["min_role"]]) for k, v in MODEL_INFO.items()]
    runs = list(ModelRun.objects.all() if request.user.is_admin_role else ModelRun.objects.filter(published=True))[:40]
    for run in runs:
        run.label = MODEL_INFO.get(run.model, {}).get("label", run.model)
    return render(request, "core/models.html", {"catalog": catalog, "runs": runs})


@require_role("admin")
@require_POST
def model_run_publish(request, pk):
    run = get_object_or_404(ModelRun, pk=pk)
    run.published = not run.published
    run.save(update_fields=["published"])
    return redirect("core:models")


@require_role("admin")
def errors(request):
    show = request.GET.get("show", "open")
    source = request.GET.get("source", "")
    qs = ErrorLog.objects.all()
    if show == "open":
        qs = qs.filter(resolved=False)
    elif show == "resolved":
        qs = qs.filter(resolved=True)
    if source in dict(ErrorLog.Source.choices):
        qs = qs.filter(source=source)
    day_ago = timezone.now() - timezone.timedelta(days=1)
    return render(request, "core/errors.html", {
        "items": qs[:100], "show": show, "source": source, "sources": ErrorLog.Source.choices,
        "open_count": ErrorLog.objects.filter(resolved=False).count(),
        "last_day": ErrorLog.objects.filter(last_seen__gte=day_ago).count(),
        "new_day": ErrorLog.objects.filter(first_seen__gte=day_ago).count(),
    })


@require_role("admin")
@require_POST
def error_toggle(request, pk):
    entry = get_object_or_404(ErrorLog, pk=pk)
    entry.resolved = not entry.resolved
    entry.resolved_at = timezone.now() if entry.resolved else None
    entry.save(update_fields=["resolved", "resolved_at"])
    return redirect(request.META.get("HTTP_REFERER") or "core:errors")


@require_role("admin")
@require_POST
def error_delete(request, pk):
    get_object_or_404(ErrorLog, pk=pk).delete()
    messages.success(request, "Error removed.")
    return redirect("core:errors")
