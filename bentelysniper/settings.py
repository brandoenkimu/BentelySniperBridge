"""Django settings for BentelySniperBridge. Works locally and on Vercel."""
import os
import sys
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

from bentelysniper.env import load_env  # noqa: E402

load_env(BASE_DIR / ".env")  # optional local file; real environment variables win


def _env_bool(name, default=False):
    return os.environ.get(name, "1" if default else "0") == "1"


def _env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


ON_VERCEL = bool(os.environ.get("VERCEL"))
TESTING = "test" in sys.argv

# --- Core -------------------------------------------------------------------

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = _env_bool("DJANGO_DEBUG", default=not ON_VERCEL)
if not DEBUG and SECRET_KEY == "dev-insecure-change-me":
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY when DJANGO_DEBUG is 0.")

ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,.vercel.app")
CSRF_TRUSTED_ORIGINS = _env_list("DJANGO_CSRF_TRUSTED_ORIGINS", "https://*.vercel.app")

BRAND_NAME = "BentelySniperBridge"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "core",
    "trading",
    "telegram_bot",
    "billing",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "core.middleware.ErrorTrackingMiddleware",
    "core.sessions.TrackSessionMiddleware",
]

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14

ROOT_URLCONF = "bentelysniper.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.brand",
            ],
        },
    },
]

WSGI_APPLICATION = "bentelysniper.wsgi.application"

# SQLite locally. Set DATABASE_URL to a hosted Postgres (for example Supabase) for real users.
from bentelysniper.dbconfig import build_database  # noqa: E402

DATABASES = {"default": build_database(os.environ.get("DATABASE_URL"), BASE_DIR, ON_VERCEL)}

# --- Authentication ---------------------------------------------------------

AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:dashboard"
LOGOUT_REDIRECT_URL = "core:landing"
MESSAGE_TAGS = {40: "danger"}

# --- Internationalisation & static files ------------------------------------

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"  # Vercel runs collectstatic when this is set
if DEBUG:
    STATIC_ROOT.mkdir(exist_ok=True)  # keeps WhiteNoise quiet in development
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        if (DEBUG or TESTING)
        else "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
WHITENOISE_USE_FINDERS = DEBUG

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Google's sign-in popup must be able to talk back to this page (Django's defaults block it).
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin-allow-popups"
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# Live (real money) records are refused unless the owner opts in.
ALLOW_LIVE_TRADING = os.environ.get("ALLOW_LIVE_TRADING") == "1"
NEWS_FEEDS = [u.strip() for u in os.environ.get("NEWS_FEEDS", "https://www.federalreserve.gov/feeds/press_all.xml,"
              "https://www.federalreserve.gov/feeds/speeches.xml,https://www.ecb.europa.eu/rss/press.html,"
              "https://www.bankofengland.co.uk/rss/news,https://www.fxstreet.com/rss/news").split(",") if u.strip()]

# Crypto payments: USDT on Tron (TRC20) to your own wallet
USDT_TRC20_ADDRESS = os.environ.get("USDT_TRC20_ADDRESS", "").strip()
USDT_KES_RATE = os.environ.get("USDT_KES_RATE", "130")
TRONGRID_API_KEY = os.environ.get("TRONGRID_API_KEY", "")

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True

# --- Telegram ---------------------------------------------------------------

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "")
TELEGRAM_ALLOWED_CHAT_IDS = _env_list("TELEGRAM_ALLOWED_CHAT_IDS")
TELEGRAM_WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")

# --- MetaTrader 5 (used by the local bridge, never on Vercel) -----------------

MT5_LOGIN = int(os.environ.get("MT5_LOGIN", "0") or 0)
MT5_PASSWORD = os.environ.get("MT5_PASSWORD", "")
MT5_SERVER = os.environ.get("MT5_SERVER", "")

# Hard-coded on purpose: this build only ever talks to demo accounts.
MT5_DEMO_ONLY = True
MT5_EXECUTION_ENABLED = _env_bool("MT5_EXECUTION_ENABLED", default=False)

# --- Risk controls ----------------------------------------------------------

RISK_PER_TRADE = 0.005          # risk 0.5% of equity per trade
MAX_DAILY_LOSS_PCT = 0.02       # stop trading for the day after a 2% drawdown
MAX_OPEN_POSITIONS = 1
SIGNAL_CONFIDENCE_THRESHOLD = 0.60


# --- Site, email, sign-in and payments ---------------------------------------

SITE_URL = os.environ.get("SITE_URL", "").rstrip("/")     # public address, e.g. https://yourdomain.com
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")  # Google Identity Services web client ID
TELEGRAM_BOT_USERNAME = os.environ.get("TELEGRAM_BOT_USERNAME", "").lstrip("@")

EMAIL_HOST = os.environ.get("EMAIL_HOST", "")
if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = _env_bool("EMAIL_USE_TLS", default=True)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"  # prints emails to the console
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "BentelySniperBridge <no-reply@localhost>")

# M-Pesa Daraja (STK Push). Leave the key and secret empty to keep payments switched off.
MPESA_ENV = os.environ.get("MPESA_ENV", "sandbox")  # sandbox or production
MPESA_CONSUMER_KEY = os.environ.get("MPESA_CONSUMER_KEY", "")
MPESA_CONSUMER_SECRET = os.environ.get("MPESA_CONSUMER_SECRET", "")
MPESA_SHORTCODE = os.environ.get("MPESA_SHORTCODE", "")
MPESA_PASSKEY = os.environ.get("MPESA_PASSKEY", "")
MPESA_TRANSACTION_TYPE = os.environ.get("MPESA_TRANSACTION_TYPE", "CustomerPayBillOnline")  # or CustomerBuyGoodsOnline
MPESA_CALLBACK_SECRET = os.environ.get("MPESA_CALLBACK_SECRET", "")
MPESA_CALLBACK_IPS = _env_list("MPESA_CALLBACK_IPS")  # optional allow-list of Safaricom source IPs
