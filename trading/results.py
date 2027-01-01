"""Figures from closed trades."""


def summary(trades):
    rows = list(trades.filter(closed_at__isnull=False, profit__isnull=False).order_by("closed_at").values("symbol", "profit", "closed_at"))
    wins = [r["profit"] for r in rows if (r["profit"] or 0) > 0]
    lost = -sum(r["profit"] for r in rows if (r["profit"] or 0) < 0)
    symbols, days = {}, {}
    for r in rows:
        symbols[r["symbol"]] = symbols.get(r["symbol"], 0) + (r["profit"] or 0)
        day = r["closed_at"].date()
        days[day] = days.get(day, 0) + (r["profit"] or 0)
    recent = sorted(days.items())[-14:]
    top = max((abs(v) for _, v in recent), default=0) or 1
    return {
        "closed": len(rows), "net": sum(r["profit"] or 0 for r in rows),
        "win_rate": 100 * len(wins) / len(rows) if rows else 0,
        "factor": sum(wins) / lost if lost else None,
        "by_symbol": sorted(symbols.items(), key=lambda x: -x[1]),
        "days": [(d, v, max(3, round(100 * abs(v) / top))) for d, v in recent],
    }
