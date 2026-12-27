"""Helpers for adapting to whatever symbols a broker offers."""


def tradable_forex_symbols(infos):
    """Names of tradable forex symbols from MT5 `symbol_info` objects.

    Brokers add suffixes (EURUSDm, EURUSD.r) and keep different lists, so the
    result is a starting point that an administrator reviews, not a guarantee.
    A symbol is kept when its path is under a Forex group and trading is not
    disabled (SYMBOL_TRADE_MODE_DISABLED == 0).
    """
    names = []
    for info in infos:
        path = (getattr(info, "path", "") or "").lower()
        if "forex" in path and getattr(info, "trade_mode", 0) != 0:
            names.append(info.name)
    return sorted(set(names))
