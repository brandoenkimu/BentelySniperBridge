from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import ACCOUNT_LIMITS, user_rank, ROLE_RANK
from trading.models import BrokerAccount

from .forms import BrokerAccountForm


def _limit(user):
    if user.is_superuser:
        return ACCOUNT_LIMITS["admin"]
    return ACCOUNT_LIMITS.get(user.effective_role, 1)


def _own_account(request, pk):
    account = get_object_or_404(BrokerAccount, pk=pk)
    if account.user_id != request.user.id and not request.user.is_admin_role:
        raise Http404
    return account


@login_required
def brokers(request):
    accounts = list(BrokerAccount.objects.filter(user=request.user))
    limit = _limit(request.user)
    form = BrokerAccountForm(request.POST or None)
    if request.method == "POST":
        if len(accounts) >= limit:
            messages.error(request, f"Your access level allows {limit} broker account{'s' if limit != 1 else ''}. Remove one or ask an administrator to raise your level.")
        elif form.is_valid():
            data = form.cleaned_data
            if BrokerAccount.objects.filter(user=request.user, server=data["server"], login=data["login"]).exists():
                form.add_error("login", "You have already registered this account.")
            else:
                account = form.save(commit=False)
                account.user = request.user
                token, account.token_hash, account.token_prefix = BrokerAccount.new_token()
                account.save()
                request.session[f"new_token_{account.pk}"] = token
                messages.success(request, "Account registered. Copy your connection token now: it is shown once.")
                return redirect("core:broker_detail", pk=account.pk)
    return render(request, "core/brokers.html", {
        "accounts": accounts, "form": form, "limit": limit, "remaining": max(limit - len(accounts), 0),
    })


@login_required
def broker_detail(request, pk):
    account = _own_account(request, pk)
    token = request.session.pop(f"new_token_{account.pk}", None)
    base = request.build_absolute_uri("/").rstrip("/")
    return render(request, "core/broker_detail.html", {
        "account": account,
        "token": token,
        "base_url": base,
        "snapshots": list(account.snapshots.all()[:12]),
        "signals": list(account.signals.all()[:8]),
    })


@login_required
@require_POST
def broker_rotate(request, pk):
    account = _own_account(request, pk)
    request.session[f"new_token_{account.pk}"] = account.rotate_token()
    messages.success(request, "New token created. The old one no longer works.")
    return redirect("core:broker_detail", pk=account.pk)


@login_required
@require_POST
def broker_delete(request, pk):
    account = _own_account(request, pk)
    label = account.label
    account.delete()
    messages.success(request, f"Removed {label} and its data.")
    return redirect("core:brokers")
