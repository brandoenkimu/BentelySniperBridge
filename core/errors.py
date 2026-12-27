"""Error tracking: one row per distinct error, a running count, and a Telegram note to admins on new ones."""
import hashlib
import logging
import os
import traceback

from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger(__name__)
_busy = False  # stops an alert about a Telegram failure from triggering another alert


def _fingerprint(source, exc_type, where, message):
    raw = f"{source}|{exc_type}|{where}|{'' if exc_type else message[:80]}"
    return hashlib.sha1(raw.encode()).hexdigest()


def record_error(source, message="", exc=None, request=None, status=None):
    """Store an error. Never raises: error tracking must not break the request that hit the error."""
    global _busy
    try:
        from .models import ErrorLog

        exc_type, tb_text, where = "", "", ""
        if exc is not None:
            exc_type = type(exc).__name__
            message = message or str(exc)
            tb_text = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))[-6000:]
            frames = traceback.extract_tb(exc.__traceback__)
            if frames:
                where = f"{os.path.basename(frames[-1].filename)}:{frames[-1].lineno}"
        message = (message or "")[:500]
        fingerprint = _fingerprint(source, exc_type, where, message)
        now = timezone.now()
        user = getattr(request, "user", None) if request is not None else None
        defaults = {
            "source": source, "message": message, "exception_type": exc_type, "traceback": tb_text,
            "path": (request.path[:200] if request is not None else ""),
            "method": (request.method if request is not None else ""),
            "status_code": status, "last_seen": now,
            "user": user if (user is not None and getattr(user, "is_authenticated", False)) else None,
        }
        entry, created = ErrorLog.objects.get_or_create(fingerprint=fingerprint, defaults=defaults)
        if not created:
            for key, value in defaults.items():
                setattr(entry, key, value)
            entry.count += 1
            entry.resolved, entry.resolved_at = False, None  # it came back, so reopen it
            entry.save()
        if created and not _busy:
            _busy = True
            try:
                _notify_admins(entry)
            finally:
                _busy = False
        return entry
    except Exception:  # noqa: BLE001
        logger.exception("Could not record an error")
        return None


def _notify_admins(entry):
    from accounts.models import User
    from telegram_bot.notify import notify_user

    text = f"New error ({entry.get_source_display()}): {entry.exception_type or 'message'} {entry.message[:140]}"
    if entry.path:
        text += f" at {entry.path}"
    for admin in User.objects.filter(Q(is_superuser=True) | Q(role="admin"), telegram_chat_id__gt=""):
        notify_user(admin, text, "billing")
