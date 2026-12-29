"""Phone numbers for every country. Stored as digits with the country code, without "+"."""
from functools import lru_cache

import phonenumbers
import pycountry


@lru_cache
def country_choices():
    rows = []
    for code in phonenumbers.SUPPORTED_REGIONS:
        country = pycountry.countries.get(alpha_2=code)
        name = getattr(country, "common_name", None) or getattr(country, "name", code)
        rows.append((code, f"{name} (+{phonenumbers.country_code_for_region(code)})"))
    return sorted(rows, key=lambda r: r[1])


def normalize(number, country="KE"):
    try:
        parsed = phonenumbers.parse(number, country or "KE")
    except phonenumbers.NumberParseException:
        raise ValueError("Enter a valid phone number.")
    if not phonenumbers.is_valid_number(parsed):
        raise ValueError("That phone number is not valid for the chosen country.")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)[1:]
