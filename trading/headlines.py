"""Market headlines. They only PAUSE new entries; they never pick a trade direction.
Headlines come from the RSS feeds in NEWS_FEEDS. Check each publisher's terms before showing them to subscribers."""
import re
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import requests
from django.conf import settings
from django.utils import timezone

HIGH = ("fomc", "rate decision", "interest rate", "monetary policy", "emergency", "intervention", "nonfarm", "payrolls",
        "cpi", "inflation", "war", "attack", "tariff", "sanction")
MEDIUM = ("speech", "speaks", "minutes", "gdp", "pmi", "retail sales", "unemployment", "jobless", "testimony", "interview", "opec")
CURRENCY_WORDS = {
    "USD": ("fed", "fomc", "powell", "dollar", "usd", "u.s.", "us ", "treasury", "nonfarm"),
    "EUR": ("ecb", "euro", "eur", "lagarde", "schnabel", "germany"),
    "GBP": ("boe", "bank of england", "pound", "sterling", "gbp", "uk "),
    "JPY": ("boj", "bank of japan", "yen", "jpy"),
    "XAU": ("gold", "xau", "war", "attack", "sanction", "tariff"),
    "AUD": ("rba", "aud", "australia"), "NZD": ("rbnz", "nzd", "new zealand"),
    "CAD": ("boc", "cad", "canada", "oil"), "CHF": ("snb", "chf", "swiss"),
    "BTC": ("bitcoin", "btc", "crypto"),
}
_cache = {"at": 0.0, "items": []}


def _has(title, words):
    padded = f" {title.lower()} "
    return any(re.search(rf"(?<![a-z]){re.escape(w.strip())}(?![a-z])", padded) for w in words)


def parse(xml_text, source=""):
    items = []
    for item in ET.fromstring(xml_text).iter("item"):
        title = " ".join((item.findtext("title") or "").split())
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        if title and published.tzinfo:
            items.append((published, title, source))
    return items


def latest():
    if time.time() - _cache["at"] > 60:
        _cache["at"], items = time.time(), []
        for url in settings.NEWS_FEEDS:
            try:
                response = requests.get(url, timeout=3, headers={"User-Agent": "BentelySniperBridge/1.0"})
                response.raise_for_status()
                host = urlparse(url).netloc.replace("www.", "").split(".")[0]
                items += parse(response.content, host)
            except (requests.RequestException, ET.ParseError):
                continue
        _cache["items"] = sorted(items, reverse=True)[:150]
    return _cache["items"]


def impact(title):
    return "H" if _has(title, HIGH) else "M" if _has(title, MEDIUM) else "L"


def for_symbol(symbol, limit=5):
    """Headlines from the last 24h that mention this symbol's currencies: (impact, minutes old, text)."""
    words = [w for code in (symbol[:3].upper(), symbol[3:6].upper()) for w in CURRENCY_WORDS.get(code, ())]
    now = timezone.now()
    rows = []
    for when, title, source in latest():
        age = max(0, int((now - when).total_seconds() // 60))
        if age <= 1440 and _has(title, words):
            rows.append((impact(title), age, f"{source}: {title}" if source else title))
    # fresh high and medium items first, then by age
    rows.sort(key=lambda r: ({"H": 0, "M": 1, "L": 2}[r[0]] if r[1] <= 240 else 3, r[1]))
    return rows[:limit]
