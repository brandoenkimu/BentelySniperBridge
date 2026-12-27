"""Small statistics helpers with no Django or ML dependencies."""
from math import sqrt

MIN_SIGNALS_FOR_VERDICT = 30


def wilson(hits, n, z=1.96):
    """95% Wilson score interval for a hit rate."""
    if n <= 0:
        return 0.0, 0.0
    p = hits / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    margin = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - margin), min(1.0, centre + margin)


def verdict(n, lo, hi):
    if n < MIN_SIGNALS_FOR_VERDICT:
        return "Too few signals"
    if lo > 0.5:
        return "Above chance, before costs"
    if hi < 0.5:
        return "Below chance"
    return "No edge detected"
