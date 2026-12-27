"""Verify a Google Identity Services ID token (the "Sign in with Google" credential)."""
from django.conf import settings


class GoogleAuthError(Exception):
    pass


def verify_credential(credential):
    """Return the verified claims, or raise GoogleAuthError. Checks signature, expiry,
    issuer and that the token was issued for this site's client ID."""
    if not settings.GOOGLE_CLIENT_ID:
        raise GoogleAuthError("Google sign-in is not configured.")
    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        claims = id_token.verify_oauth2_token(credential, google_requests.Request(), settings.GOOGLE_CLIENT_ID)
    except Exception as exc:  # any failure means the credential cannot be trusted
        raise GoogleAuthError("Google could not verify your sign-in.") from exc
    if claims.get("iss") not in ("accounts.google.com", "https://accounts.google.com"):
        raise GoogleAuthError("Unexpected token issuer.")
    return claims
