from django.conf import settings

from billing.mpesa import is_configured


def brand(request):
    return {
        "BRAND_NAME": settings.BRAND_NAME,
        "GOOGLE_CLIENT_ID": settings.GOOGLE_CLIENT_ID,
        "PAYMENTS_ENABLED": is_configured() and bool(settings.MPESA_CALLBACK_SECRET),
    }
