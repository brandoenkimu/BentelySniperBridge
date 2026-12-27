"""Runs model cycles: fetch prices, score the model, record the signal, alert
Telegram, and (only if enabled) place a risk-sized demo order."""
import numpy as np
from django.conf import settings
from django.utils import timezone

from telegram_bot.notify import send_message

from .models import DailyBaseline, Signal, Trade, WatchedSymbol
from .mt5_client import MT5Client, MT5Error
from .risk import daily_loss_breached, position_size
from .strategy import predict_next


def _stop_distance(df):
    """Stop distance in price units: two standard deviations of the last 20 bars."""
    log_ret = np.log(df["close"].astype(float)).diff().tail(20)
    price = float(df["close"].iloc[-1])
    return price * float(log_ret.std()) * 2


def run_cycle(symbol="EURUSD", timeframe_name="H1"):
    """One symbol, one timeframe. Returns (signal, trade)."""
    client = MT5Client()
    client.connect()
    try:
        return _cycle(client, symbol, timeframe_name)
    finally:
        client.shutdown()


def run_watchlist():
    """Every enabled WatchedSymbol. Returns a list of (item, signal, trade, error)."""
    client = MT5Client()
    client.connect()
    results = []
    try:
        for item in WatchedSymbol.objects.filter(enabled=True):
            try:
                signal, trade = _cycle(client, item.symbol, item.timeframe)
                results.append((item, signal, trade, None))
            except (MT5Error, ValueError) as exc:
                results.append((item, None, None, exc))
    finally:
        client.shutdown()
    return results


def _cycle(client, symbol, timeframe_name):
    account = client.snapshot()
    df = client.get_rates(symbol, client.timeframe(timeframe_name))
    prediction = predict_next(df, threshold=settings.SIGNAL_CONFIDENCE_THRESHOLD)

    signal = Signal.objects.create(
        symbol=symbol,
        timeframe=timeframe_name,
        direction=prediction.direction,
        probability_up=prediction.probability_up,
        price=float(df["close"].iloc[-1]),
    )
    send_message(
        f"{settings.BRAND_NAME} | {symbol} {timeframe_name}: "
        f"{prediction.direction.upper()} (P(up)={prediction.probability_up:.2f}). "
        "Demo model output, not financial advice."
    )
    return signal, _maybe_execute(client, account, signal, df)


def _maybe_execute(client, account, signal, df):
    if signal.direction == Signal.Direction.HOLD or not settings.MT5_EXECUTION_ENABLED:
        return None
    if not settings.MT5_DEMO_ONLY or not account.is_demo:
        raise MT5Error("Execution blocked: demo-only mode is enforced.")

    today = timezone.now().date()
    baseline, _ = DailyBaseline.objects.get_or_create(
        day=today, defaults={"start_equity": account.equity}
    )
    if daily_loss_breached(baseline.start_equity, account.equity, settings.MAX_DAILY_LOSS_PCT):
        return None
    if client.open_positions_count() >= settings.MAX_OPEN_POSITIONS:
        return None

    side = signal.direction
    price = float(df["close"].iloc[-1])
    distance = _stop_distance(df)
    stop_loss = price - distance if side == "buy" else price + distance

    spec = client.symbol_spec(signal.symbol)
    loss_per_lot = client.loss_per_lot(signal.symbol, side, price, stop_loss)
    volume = position_size(
        equity=account.equity,
        risk_pct=settings.RISK_PER_TRADE,
        loss_per_lot=loss_per_lot,
        volume_min=spec["volume_min"],
        volume_max=spec["volume_max"],
        volume_step=spec["volume_step"],
    )
    if volume == 0.0:
        return None  # smallest allowed lot would break the risk rule: skip

    result = client.place_market_order(signal.symbol, side, volume, stop_loss)
    trade = Trade.objects.create(
        symbol=signal.symbol,
        side=side,
        volume=volume,
        entry_price=float(result.price),
        stop_loss=stop_loss,
        ticket=int(result.order),
        mode="demo",
        signal=signal,
    )
    send_message(
        f"{settings.BRAND_NAME} | DEMO order {side.upper()} {volume} {signal.symbol} "
        f"ticket {trade.ticket}, stop {stop_loss:.5f}."
    )
    return trade
