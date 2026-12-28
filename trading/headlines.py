"""Official central-bank headlines. They only PAUSE new entries; they never pick a trade direction."""
import time
import xml.etree.ElementTree as ET
from datetime import timedelta
from email.utils import parsedate_to_datetime

import requests
from django.conf import settings
from django.utils import timezone

RISK_WORDS = ("fomc", "monetary policy", "rate decision", "interest rate", "emergency", "intervention", "chair")
_cache = {"at": 0.0, "items": []}


def parse(xml_text):
    items = []
    for item in ET.fromstring(xml_text).iter("item"):
        title = (item.findtext("title") or "").strip()
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if title and published.tzinfo:
            items.append((published, title))
    return items


def latest():
    if time.time() - _cache["at"] > 120:
        _cache["at"], items = time.time(), []
        for url in settings.NEWS_FEEDS:
            try:
                response = requests.get(url, timeout=4)
                response.raise_for_status()
                items += parse(response.content)
            except (requests.RequestException, ET.ParseError):
                continue
        _cache["items"] = sorted(items, reverse=True)[:30]
    return _cache["items"]


def summary():
    """(newest headline, True if a market-moving one appeared in the last 30 minutes)."""
    items = latest()
    since = timezone.now() - timedelta(minutes=30)
    risky = [t for when, t in items if when >= since and any(w in t.lower() for w in RISK_WORDS)]
    return (risky[0] if risky else items[0][1] if items else "none"), bool(risky)
