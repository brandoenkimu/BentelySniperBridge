import logging
import os

from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bentelysniper.settings")


def _not_configured(environ, start_response):
    body = b"The site is not configured yet. The site owner should check the runtime logs.\n"
    start_response("503 Service Unavailable", [("Content-Type", "text/plain; charset=utf-8"),
                                               ("Content-Length", str(len(body)))])
    return [body]


try:
    application = get_wsgi_application()
except ImproperlyConfigured:
    # Without this a missing setting crashes the whole function (Vercel: FUNCTION_INVOCATION_FAILED).
    logging.getLogger(__name__).exception("Django could not start: check the environment variables")
    application = _not_configured

app = application  # some hosts look for `app`
