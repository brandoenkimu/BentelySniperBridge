from django.core.exceptions import PermissionDenied, SuspiciousOperation
from django.http import Http404

from .errors import record_error


class ErrorTrackingMiddleware:
    """Records unhandled exceptions (not 404 or 403) and lets Django carry on as normal."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        if isinstance(exception, (Http404, PermissionDenied, SuspiciousOperation)):
            return None
        record_error("api" if request.path.startswith("/api/") else "web", exc=exception, request=request, status=500)
        return None
