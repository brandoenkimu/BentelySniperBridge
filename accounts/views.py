import json
import re

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import RegisterForm, style_fields
from .google import GoogleAuthError, verify_credential
from .models import User


def auth_view(request, mode="login"):
    if request.GET.get("plan"):  # came from a plan button: go on to payment afterwards
        request.session["post_login_next"] = reverse("billing:pricing")
    if request.user.is_authenticated:
        return redirect("billing:pricing" if request.GET.get("plan") else "core:dashboard")

    login_form = style_fields(AuthenticationForm(request))
    register_form = style_fields(RegisterForm())

    if request.method == "POST":
        if mode == "login":
            login_form = style_fields(AuthenticationForm(request, data=request.POST))
            if login_form.is_valid():
                login(request, login_form.get_user())
                return redirect(request.session.pop("post_login_next", None) or "core:dashboard")
        else:
            register_form = style_fields(RegisterForm(request.POST))
            if register_form.is_valid():
                user = register_form.save()
                login(request, user)
                messages.success(request, "Welcome! Your account is ready.")
                return redirect(request.session.pop("post_login_next", None) or "core:dashboard")

    return render(
        request,
        "accounts/auth.html",
        {
            "mode": mode,
            "login_form": login_form,
            "register_form": register_form,
        },
    )


@require_POST
def logout_view(request):
    logout(request)
    return redirect("core:landing")


def _unique_username(email):
    base = re.sub(r"[^\w.@+-]", "", email.split("@")[0])[:30] or "user"
    name, n = base, 1
    while User.objects.filter(username__iexact=name).exists():
        n += 1
        name = f"{base[:26]}{n}"
    return name


@require_POST
def google_auth(request):
    """Sign in, sign up or link with a Google credential. CSRF-protected JSON endpoint."""
    from django.conf import settings

    if not settings.GOOGLE_CLIENT_ID:
        return JsonResponse({"error": "Google sign-in is not configured."}, status=404)
    try:
        body = json.loads(request.body or b"{}")
        claims = verify_credential(str(body.get("credential", "")))
    except (json.JSONDecodeError, GoogleAuthError) as exc:
        return JsonResponse({"error": str(exc) if isinstance(exc, GoogleAuthError) else "Invalid request."}, status=400)

    sub, email = claims.get("sub"), (claims.get("email") or "").lower()
    if not sub or not email or not claims.get("email_verified"):
        return JsonResponse({"error": "Your Google email address must be verified."}, status=400)

    # Connecting Google to an account you are already signed in to
    if body.get("mode") == "link":
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Sign in first."}, status=403)
        if User.objects.filter(google_sub=sub).exclude(pk=request.user.pk).exists():
            return JsonResponse({"error": "That Google account is already connected to another user."}, status=400)
        request.user.google_sub = sub
        request.user.save(update_fields=["google_sub"])
        messages.success(request, "Google connected. You can now sign in with it.")
        return JsonResponse({"ok": True, "redirect": reverse("core:profile")})

    user = User.objects.filter(google_sub=sub).first()
    if user is None:
        # Never attach Google to an existing password account by email alone: the email on that
        # account was never verified, so a stranger could have registered it first.
        if User.objects.filter(email__iexact=email).exists():
            return JsonResponse({"error": "An account with this email already exists. Sign in with your password, then connect Google in your profile."}, status=400)
        user = User(username=_unique_username(email), email=email, first_name=claims.get("given_name", "")[:150],
                    last_name=claims.get("family_name", "")[:150], google_sub=sub, accepted_terms=True, role=User.Role.STARTER)
        user.set_unusable_password()
        user.save()
    if not user.is_active:
        return JsonResponse({"error": "This account is disabled."}, status=403)
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    target = request.session.pop("post_login_next", None) or reverse("core:dashboard")
    if not url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        target = reverse("core:dashboard")
    return JsonResponse({"ok": True, "redirect": target})
