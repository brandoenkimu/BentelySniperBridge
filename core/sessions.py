from django.contrib.sessions.models import Session
from django.utils import timezone

from .models import UserSession


class TrackSessionMiddleware:
    """Record each signed-in browser, refreshing at most every five minutes."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        user, key = getattr(request, "user", None), getattr(getattr(request, "session", None), "session_key", None)
        if user is not None and user.is_authenticated and key:
            row = UserSession.objects.filter(session_key=key).first()
            if row is None or (timezone.now() - row.last_seen).total_seconds() > 300:
                forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip()
                UserSession.objects.update_or_create(session_key=key, defaults={
                    "user": user, "ip": (forwarded or request.META.get("REMOTE_ADDR", ""))[:45],
                    "device": request.META.get("HTTP_USER_AGENT", "")[:200]})
        return response


def end(rows):
    """Sign those browsers out. Bridge tokens are untouched, so trading and alerts carry on."""
    Session.objects.filter(session_key__in=[r.session_key for r in rows]).delete()
    count = len(rows)
    UserSession.objects.filter(pk__in=[r.pk for r in rows]).delete()
    return count
