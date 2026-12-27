"""M-Pesa Express (STK Push) client for Safaricom Daraja."""
import base64
import re
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from django.conf import settings

SANDBOX_SHORTCODE = "174379"
# The public sandbox passkey published in Safaricom's Daraja documentation (sandbox only).
SANDBOX_PASSKEY = "bfb279f9aa9bdbcf158e97dd71a467cd2e0c893059b10f78e6b72ada1ed2c919"
HOSTS = {"sandbox": "https://sandbox.safaricom.co.ke", "production": "https://api.safaricom.co.ke"}
_token_cache = {"token": None, "expires": 0.0}


class MpesaError(Exception):
    pass


def normalize_msisdn(raw):
    """Return a Kenyan number as 2547XXXXXXXX (or 2541XXXXXXXX). Raises ValueError if it is not one."""
    digits = re.sub(r"[\s\-()+]", "", raw or "")
    if re.fullmatch(r"0[17]\d{8}", digits):
        return "254" + digits[1:]
    if re.fullmatch(r"254[17]\d{8}", digits):
        return digits
    if re.fullmatch(r"[17]\d{8}", digits):
        return "254" + digits
    raise ValueError("Enter a Kenyan M-Pesa number such as 0712345678.")


def is_configured():
    return bool(settings.MPESA_CONSUMER_KEY and settings.MPESA_CONSUMER_SECRET)


def _env():
    env = settings.MPESA_ENV if settings.MPESA_ENV in HOSTS else "sandbox"
    return env, HOSTS[env]


def shortcode_and_passkey():
    env, _ = _env()
    shortcode = settings.MPESA_SHORTCODE or (SANDBOX_SHORTCODE if env == "sandbox" else "")
    passkey = settings.MPESA_PASSKEY or (SANDBOX_PASSKEY if env == "sandbox" else "")
    if not shortcode or not passkey:
        raise MpesaError("M-Pesa shortcode and passkey are not configured.")
    return shortcode, passkey


def timestamp():
    return datetime.now(ZoneInfo("Africa/Nairobi")).strftime("%Y%m%d%H%M%S")


def password(shortcode, passkey, ts):
    return base64.b64encode(f"{shortcode}{passkey}{ts}".encode()).decode()


def access_token():
    if _token_cache["token"] and _token_cache["expires"] > time.time() + 30:
        return _token_cache["token"]
    _, host = _env()
    try:
        response = requests.get(f"{host}/oauth/v1/generate", params={"grant_type": "client_credentials"},
                                auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET), timeout=20)
        response.raise_for_status()
        data = response.json()
        _token_cache.update(token=data["access_token"], expires=time.time() + int(data.get("expires_in", 3599)))
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise MpesaError("Could not reach M-Pesa. Please try again.") from exc
    return _token_cache["token"]


def _post(path, payload):
    _, host = _env()
    try:
        response = requests.post(f"{host}{path}", json=payload, timeout=30,
                                 headers={"Authorization": f"Bearer {access_token()}", "Content-Type": "application/json"})
        data = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise MpesaError("Could not reach M-Pesa. Please try again.") from exc
    return data


def stk_push(phone, amount, reference, description, callback_url):
    shortcode, passkey = shortcode_and_passkey()
    ts = timestamp()
    data = _post("/mpesa/stkpush/v1/processrequest", {
        "BusinessShortCode": shortcode,
        "Password": password(shortcode, passkey, ts),
        "Timestamp": ts,
        "TransactionType": settings.MPESA_TRANSACTION_TYPE,
        "Amount": int(amount),
        "PartyA": phone,
        "PartyB": shortcode,
        "PhoneNumber": phone,
        "CallBackURL": callback_url,
        "AccountReference": reference[:12],
        "TransactionDesc": description[:13],
    })
    if str(data.get("ResponseCode")) != "0":
        raise MpesaError(data.get("errorMessage") or data.get("ResponseDescription") or "M-Pesa rejected the request.")
    return data


def stk_query(checkout_request_id):
    shortcode, passkey = shortcode_and_passkey()
    ts = timestamp()
    return _post("/mpesa/stkpushquery/v1/query", {
        "BusinessShortCode": shortcode, "Password": password(shortcode, passkey, ts),
        "Timestamp": ts, "CheckoutRequestID": checkout_request_id,
    })
