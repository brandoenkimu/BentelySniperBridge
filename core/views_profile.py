from django.conf import settings
from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm, SetPasswordForm
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from billing.models import active_subscriptions
from telegram_bot import linking
from trading.models import BrokerAccount

from .forms import ProfileForm, _style


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile saved.")
        return redirect("core:profile")
    subs = list(active_subscriptions(request.user))
    return render(request, "core/profile.html", {
        "form": form,
        "subscriptions": subs,
        "has_google": bool(request.user.google_sub),
        "has_password": request.user.has_usable_password(),
        "accounts": BrokerAccount.objects.filter(user=request.user),
        "telegram_ready": bool(settings.TELEGRAM_BOT_TOKEN),
    })


@login_required
def password(request):
    Form = PasswordChangeForm if request.user.has_usable_password() else SetPasswordForm
    form = Form(request.user, request.POST or None)
    _style(form)
    if request.method == "POST" and form.is_valid():
        form.save()
        update_session_auth_hash(request, form.user)  # keep the user signed in
        messages.success(request, "Password updated.")
        return redirect("core:profile")
    return render(request, "core/password.html", {"form": form, "setting": not request.user.has_usable_password()})


@login_required
@require_POST
def telegram_connect(request):
    _, link = linking.create_link(request.user)
    if not link:
        messages.error(request, "Telegram is not set up on this site yet. Please tell an administrator.")
        return redirect("core:profile")
    return render(request, "core/telegram_connect.html", {"link": link})


@login_required
@require_POST
def telegram_unlink(request):
    linking.unlink(request.user)
    messages.success(request, "Telegram disconnected.")
    return redirect("core:profile")


@login_required
@require_POST
def delete_account(request):
    if request.POST.get("confirm", "").strip() != request.user.username:
        messages.error(request, "Type your username exactly to delete your account.")
        return redirect("core:profile")
    user = request.user
    logout(request)
    user.delete()
    messages.success(request, "Your account and its data were deleted.")
    return redirect("core:landing")
