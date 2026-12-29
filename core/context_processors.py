from django.conf import settings

from billing.mpesa import is_configured


def brand(request):
    from .notices import for_user

    user = getattr(request, "user", None)
    return {
        "NOTICE_COUNT": (lambda: sum(r[0] == "action" for r in for_user(user))) if user and user.is_authenticated else 0,
        "BRAND_NAME": settings.BRAND_NAME,
        "GOOGLE_CLIENT_ID": settings.GOOGLE_CLIENT_ID,
        "PAYMENTS_ENABLED": is_configured() and bool(settings.MPESA_CALLBACK_SECRET),
    }
