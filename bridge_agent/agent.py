"""BentelySniperBridge agent.

Runs on your own Windows PC or VPS next to MetaTrader 5. It reads closed bars,
scores the model locally and pushes bars, signals, trades and account snapshots
to your website with a per-account token. Your broker password never leaves
this machine, and the agent refuses any account that is not a demo account.
"""
import argparse
import os
import sys
import time

import pandas as pd
import requests

try:  # imported as a package (tests) or run as a script
    from .risk import daily_loss_breached, position_size
    from .strategy import Prediction, predict_next
except ImportError:
    from risk import daily_loss_breached, position_size
    from strategy import Prediction, predict_next

BAR_BATCH = 3  # latest closed bars to upload each cycle
HISTORY_BARS = 500  # uploaded once per symbol so the warehouse can train and score models


class SubscriptionRequired(Exception):
    pass


class Api:
    def __init__(self, base_url, token, session=None):
        self.base = base_url.rstrip("/") + "/api/v1/"
        self.session = session or requests.Session()
        self.session.headers.update({"Authorization": f"Bearer {token}", "Content-Type": "application/json"})

    @staticmethod
    def _check(response):
        if response.status_code == 402:
            raise SubscriptionRequired(response.json().get("error", "A paid plan is needed."))
        response.raise_for_status()
        return response.json()

    def get(self, path):
        return self._check(self.session.get(self.base + path, timeout=60))

    def post(self, path, payload):
        return self._check(self.session.post(self.base + path, json=payload, timeout=60))


class Mt5Adapter:
    """The only place that touches the MetaTrader5 package (Windows only)."""

    def __init__(self, login, password, server):
        import MetaTrader5 as mt5
        self.mt5 = mt5
        if not mt5.initialize(login=login, password=password, server=server):
            raise RuntimeError(f"MT5 initialize failed: {mt5.last_error()}")

    def account(self):
        info = self.mt5.account_info()
        if info is None:
            raise RuntimeError("Could not read account information")
        return {
            "demo": info.trade_mode == self.mt5.ACCOUNT_TRADE_MODE_DEMO, "balance": info.balance, "equity": info.equity,
            "margin_free": info.margin_free, "leverage": info.leverage, "currency": info.currency,
        }

    def closed_bars(self, symbol, timeframe, count=1500):
        self.mt5.symbol_select(symbol, True)
        tf = getattr(self.mt5, f"TIMEFRAME_{timeframe}")
        rates = self.mt5.copy_rates_from_pos(symbol, tf, 1, count)  # start at 1: skip the forming bar
        if rates is None or len(rates) == 0:
            raise RuntimeError(f"No data for {symbol} {timeframe}")
        return [{"time": int(r["time"]), "open": float(r["open"]), "high": float(r["high"]), "low": float(r["low"]),
                 "close": float(r["close"]), "volume": float(r["tick_volume"])} for r in rates]

    def positions_total(self):
        return len(self.mt5.positions_get() or [])

    def has_position(self, symbol):
        return bool(self.mt5.positions_get(symbol=symbol))

    def spec(self, symbol):
        info = self.mt5.symbol_info(symbol)
        return {"min": info.volume_min, "max": info.volume_max, "step": info.volume_step}

    def loss_per_lot(self, symbol, side, price, stop):
        kind = self.mt5.ORDER_TYPE_BUY if side == "buy" else self.mt5.ORDER_TYPE_SELL
        profit = self.mt5.order_calc_profit(kind, symbol, 1.0, price, stop)
        if profit is None:
            raise RuntimeError("order_calc_profit failed")
        return abs(profit)

    def place(self, symbol, side, volume, stop):
        tick = self.mt5.symbol_info_tick(symbol)
        buy = side == "buy"
        request = {
            "action": self.mt5.TRADE_ACTION_DEAL, "symbol": symbol, "volume": volume,
            "type": self.mt5.ORDER_TYPE_BUY if buy else self.mt5.ORDER_TYPE_SELL,
            "price": tick.ask if buy else tick.bid, "sl": stop,
            "tp": (tick.ask if buy else tick.bid) * 3 - stop * 2,  # take profit at twice the risk "deviation": 20, "magic": 20260101,
            "comment": "bentely_agent", "type_time": self.mt5.ORDER_TIME_GTC, "type_filling": self.mt5.ORDER_FILLING_IOC,
        }
        check = self.mt5.order_check(request)
        if check is None or check.retcode != 0:
            raise RuntimeError(f"order_check failed: {check}")
        result = self.mt5.order_send(request)
        if result is None or result.retcode != self.mt5.TRADE_RETCODE_DONE:
            raise RuntimeError(f"order rejected: {result}")
        return {"price": float(result.price), "ticket": int(result.order)}

    def shutdown(self):
        self.mt5.shutdown()


class Agent:
    def __init__(self, api, mt5, execute=False, log=print):
        self.api, self.mt5, self.execute, self.log = api, mt5, execute, log
        self.day, self.day_start_equity = None, None
        self.signalled = {}  # last bar a signal was sent for
        self.reason = ""
        self.seeded = set()  # symbol/timeframe pairs whose history has been uploaded

    def run_once(self):
        config = self.api.get("config")
        account = self.mt5.account()
        if not account["demo"] and os.environ.get("ALLOW_LIVE") != "1":
            raise RuntimeError("Refusing to run: this is not a demo account. Set ALLOW_LIVE=1 to accept the risk.")
        self.mode = "demo" if account["demo"] else "live"
        self.api.post("heartbeat", {})
        self.api.post("snapshot", {
            "balance": account["balance"], "equity": account["equity"], "margin_free": account.get("margin_free"),
            "leverage": account.get("leverage"), "currency": account.get("currency"), "open_positions": self.mt5.positions_total(),
        })
        today = time.strftime("%Y-%m-%d", time.gmtime())
        if self.day != today:
            self.day, self.day_start_equity = today, account["equity"]
        results = []
        self.allowed = config.get("models_allowed", ["logistic"])
        for item in config["symbols"]:
            try:
                results.append(self._cycle(item["symbol"], item["timeframe"], config["risk"], account, item.get("model", "logistic")))
            except SubscriptionRequired:
                raise
            except Exception as exc:  # one bad symbol must not stop the others
                self.log(f"{item['symbol']} {item['timeframe']}: {exc}")
                self._report(exc, f"{item['symbol']} {item['timeframe']}")
        return results

    def _report(self, exc, where):
        try:
            self.api.post("errors", {"message": f"{type(exc).__name__}: {exc}", "where": where})
        except Exception:  # reporting is best effort
            pass

    def _cycle(self, symbol, timeframe, risk, account, model="logistic"):
        bars = self.mt5.closed_bars(symbol, timeframe)
        key = (symbol, timeframe)
        batch = bars[-HISTORY_BARS:] if key not in self.seeded else bars[-BAR_BATCH:]  # first time: upload history for training
        self.api.post("bars", {"symbol": symbol, "timeframe": timeframe, "bars": batch})
        self.seeded.add(key)
        frame = pd.DataFrame(bars)
        frame.index = pd.to_datetime(frame["time"], unit="s")
        prediction, used = self._predict(frame, risk["confidence_threshold"], model)
        last = bars[-1]
        if self.signalled.get(key) != last["time"]:  # once per bar, so alerts are not repeated
            self.api.post("signals", {
                "symbol": symbol, "timeframe": timeframe, "direction": prediction.direction, "model": used, "reason": self.reason,
                "probability_up": prediction.probability_up, "price": last["close"], "bar_time": last["time"],
            })
            self.signalled[key] = last["time"]
        trade = None
        if self.execute and prediction.direction != "hold":
            trade = self._maybe_trade(symbol, prediction.direction, frame, risk, account)
        self.log(f"{symbol} {timeframe} [{model}] {prediction.direction} p_up={prediction.probability_up:.3f}" + (f" order {trade['ticket']}" if trade else ""))
        return prediction.direction, trade

    def _predict(self, frame, threshold, model):
        """One model, or with ENSEMBLE=1 a vote of every model the plan allows."""
        if os.environ.get("ENSEMBLE") != "1":
            result = predict_next(frame, threshold=threshold, model=model)
            self.reason = f"{model} p_up {result.probability_up:.2f}, needs {threshold:.2f}"
            return result, model
        threshold = float(os.environ.get("SCALP_THRESHOLD", "0.55"))
        votes, names = [], []
        for name in self.allowed:
            try:
                votes.append(predict_next(frame, threshold=threshold, model=name).probability_up)
                names.append(name)
            except Exception as exc:  # one failing model must not silence the rest
                self.log(f"{name}: {exc}")
        if not votes:
            raise RuntimeError("No model could score this symbol")
        p_up = sum(votes) / len(votes)
        agree = sum((v > 0.5) == (p_up > 0.5) for v in votes) * 2 > len(votes)
        direction = "hold"
        if agree and p_up >= threshold:
            direction = "buy"
        elif agree and p_up <= 1 - threshold:
            direction = "sell"
        detail = ", ".join(f"{n} {v:.2f}" for n, v in zip(names, votes))
        self.reason = f"{detail}; average p_up {p_up:.2f}, needs {threshold:.2f}"
        return Prediction(direction=direction, probability_up=p_up), f"ensemble of {len(votes)}"

    def _maybe_trade(self, symbol, side, frame, risk, account):
        if daily_loss_breached(self.day_start_equity, account["equity"], risk["max_daily_loss_pct"]):
            return None
        if self.mt5.positions_total() >= risk["max_open_positions"]:
            return None
        has_position = getattr(self.mt5, "has_position", None)
        if has_position and has_position(symbol):
            return None  # one open position per symbol
        price = float(frame["close"].iloc[-1])
        sigma = float(frame["close"].pct_change().tail(20).std())
        distance = price * sigma * 2
        stop = price - distance if side == "buy" else price + distance
        spec = self.mt5.spec(symbol)
        volume = position_size(account["equity"], risk["risk_per_trade"], self.mt5.loss_per_lot(symbol, side, price, stop),
                               spec["min"], spec["max"], spec["step"])
        if volume == 0.0:
            return None  # the smallest allowed lot would break the risk rule
        placed = self.mt5.place(symbol, side, volume, stop)
        self.api.post("trades", {"symbol": symbol, "side": side, "volume": volume, "entry_price": placed["price"],
                                 "stop_loss": stop, "ticket": placed["ticket"], "mode": self.mode})
        return placed


def load_env_file():
    """Read a .env file next to this script, or in the current folder, if python-dotenv is installed."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    from pathlib import Path
    for candidate in (Path(__file__).with_name(".env"), Path.cwd() / ".env"):
        if candidate.is_file():
            load_dotenv(candidate, override=False)


def main(argv=None):
    load_env_file()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true", help="Run one cycle and exit.")
    parser.add_argument("--interval", type=int, default=300, help="Seconds between cycles.")
    args = parser.parse_args(argv)

    url, token = os.environ.get("BRIDGE_URL"), os.environ.get("BRIDGE_TOKEN")
    if not url or not token:
        sys.exit("Set BRIDGE_URL and BRIDGE_TOKEN first.")
    mt5 = Mt5Adapter(int(os.environ.get("MT5_LOGIN", "0")), os.environ.get("MT5_PASSWORD", ""), os.environ.get("MT5_SERVER", ""))
    agent = Agent(Api(url, token), mt5, execute=os.environ.get("MT5_EXECUTION_ENABLED") == "1")
    try:
        while True:
            try:
                agent.run_once()
            except SubscriptionRequired as exc:
                print(f"{exc}")
            except Exception as exc:
                print(f"cycle failed: {exc}")
            if args.once:
                break
            time.sleep(args.interval)
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
