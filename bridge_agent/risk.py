"""Pure risk-management functions. No I/O, so they are easy to test."""
import math


def position_size(
    equity,
    risk_pct,
    loss_per_lot,
    volume_min=0.01,
    volume_max=100.0,
    volume_step=0.01,
):
    """Return a lot size so that a stop-out loses roughly `risk_pct` of equity.

    Returns 0.0 when the trade is too small to meet the broker's minimum
    volume, which tells the caller to skip the trade.
    """
    if equity <= 0 or loss_per_lot <= 0 or risk_pct <= 0:
        return 0.0

    raw_volume = (equity * risk_pct) / loss_per_lot
    steps = math.floor(raw_volume / volume_step + 1e-9)  # epsilon avoids float round-down
    volume = round(steps * volume_step, 2)

    if volume < volume_min:
        return 0.0
    return min(volume, volume_max)


def daily_loss_breached(start_equity, current_equity, max_loss_pct):
    """True once the drawdown since the start of the day reaches the limit."""
    if start_equity <= 0:
        return True
    drawdown = (start_equity - current_equity) / start_equity
    return drawdown >= max_loss_pct
