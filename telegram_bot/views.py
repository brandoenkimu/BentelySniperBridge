import json

from django.conf import settings
from django.http import HttpResponseBadRequest, HttpResponseForbidden, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from core.errors import record_error

from .bot import handle_update


@csrf_exempt
@require_POST
def webhook(request):
    """Receives updates from Telegram. Set it up with: python manage.py telegram_setup"""
    secret = settings.TELEGRAM_WEBHOOK_SECRET
    if secret and request.headers.get("X-Telegram-Bot-Api-Secret-Token") != secret:
        return HttpResponseForbidden()
    try:
        update = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return HttpResponseBadRequest("Invalid JSON")
    try:
        handle_update(update)
    except Exception as exc:  # noqa: BLE001  (answer 200 so Telegram does not retry forever)
        record_error("telegram", exc=exc, request=request)
    return JsonResponse({"ok": True})
