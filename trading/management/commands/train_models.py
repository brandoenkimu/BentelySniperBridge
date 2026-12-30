import time

import pandas as pd
from django.core.management.base import BaseCommand, CommandError

from trading.evaluation import synthetic_series, walk_forward
from trading.modelinfo import MODEL_INFO
from trading.models import ModelRun, PriceBar, WatchedSymbol


CURRENCIES = {"USD", "EUR", "GBP", "JPY", "CHF", "AUD", "NZD", "CAD", "SEK", "NOK", "DKK", "SGD", "HKD", "ZAR",
              "MXN", "TRY", "PLN", "CNH", "HUF", "CZK", "KES"}
METALS = {"XAU", "XAG", "XPT", "XPD"}


def is_fx_or_metal(base, quote):
    """Uses the currencies the broker reports, so any naming works (GOLD, EURUSD.m, #XAUUSD)."""
    base, quote = base.upper(), quote.upper()
    return base != quote and quote in CURRENCIES and (base in CURRENCIES or base in METALS)


class Command(BaseCommand):
    help = "Train and evaluate models with walk-forward testing, and record the results (shown on the Models page)."

    def add_arguments(self, parser):
        parser.add_argument("--symbol")
        parser.add_argument("--timeframe", default="H1")
        parser.add_argument("--models", default=",".join(MODEL_INFO), help="Comma-separated model names")
        parser.add_argument("--train-bars", type=int, default=500)
        parser.add_argument("--step", type=int, default=100)
        parser.add_argument("--csv", help="CSV file with a 'close' column (for example exported from MT5)")
        parser.add_argument("--synthetic", action="store_true", help="Evaluate on made-up data: one random, one with a planted edge")
        parser.add_argument("--broker", action="store_true", help="Every forex and metal symbol from the open MT5 terminal")
        parser.add_argument("--bars", type=int, default=3000, help="Candles per symbol with --broker")
        parser.add_argument("--publish", action="store_true", help="Show the results to members on the Models page")

    def handle(self, *args, **options):
        datasets = self._datasets(options)
        names = [m.strip() for m in options["models"].split(",") if m.strip()]
        for name in names:
            if name not in MODEL_INFO:
                raise CommandError(f"Unknown model '{name}'. Choose from: {', '.join(MODEL_INFO)}")
        for label, timeframe, source, frame in datasets:
            for name in names:
                started = time.time()
                train = min(options["train_bars"], MODEL_INFO[name]["max_train"])
                try:
                    result = walk_forward(frame, model=name, train_bars=train, step=options["step"])
                except ValueError as exc:
                    self.stderr.write(f"{label} {name}: skipped ({exc})")
                    continue
                ModelRun.objects.create(
                    model=name, symbol=label, timeframe=timeframe, source=source, bars=result["bars"], train_bars=train,
                    signals=result["signals"], hits=result["hits"], hit_rate=result["hit_rate"], lo=result["lo"], hi=result["hi"],
                    accuracy_all=result["accuracy_all"], verdict=result["verdict"], seconds=round(time.time() - started, 2),
                    published=options["publish"],
                )
                rate = f"{result['hit_rate']:.1%}" if result["hit_rate"] is not None else "n/a"
                self.stdout.write(f"{label:>14} {timeframe:>4} {name:>9}  signals={result['signals']:>4}  hit={rate:>6}  {result['verdict']}")

    def _datasets(self, options):
        tf = options["timeframe"]
        if options["synthetic"]:
            return [("SYNTH-RANDOM", tf, "synthetic", synthetic_series("random")), ("SYNTH-PLANTED", tf, "synthetic", synthetic_series("planted"))]
        if options["broker"]:
            return self._broker(options["symbol"], tf, options["bars"])
        if options["csv"]:
            frame = pd.read_csv(options["csv"])
            if "close" not in frame.columns:
                raise CommandError("The CSV needs a 'close' column.")
            return [(options["symbol"] or "CSV", tf, "csv", frame)]
        symbols = [options["symbol"]] if options["symbol"] else sorted(set(WatchedSymbol.objects.filter(enabled=True, timeframe=tf).values_list("symbol", flat=True)))
        sets = []
        for symbol in symbols:
            rows = list(PriceBar.objects.filter(symbol=symbol, timeframe=tf).order_by("time").values_list("time", "close")[:6000])
            if rows:
                sets.append((symbol, tf, "db", pd.DataFrame({"close": [r[1] for r in rows]}, index=[r[0] for r in rows])))
        if not sets:
            raise CommandError("No price bars found. Connect an agent first, or try --synthetic or --csv.")
        return sets

    def _broker(self, only, timeframe, count):
        """Candles read straight from the logged-in MT5 terminal on this PC."""
        try:
            import MetaTrader5 as mt5
        except ImportError:
            raise CommandError("Install it first: pip install -r requirements-bridge.txt (Windows only).")
        if not mt5.initialize():
            raise CommandError(f"Open MT5 and log in first: {mt5.last_error()}")
        sets = []
        try:
            frame_code = getattr(mt5, f"TIMEFRAME_{timeframe}", None)
            if frame_code is None:
                raise CommandError(f"Unknown timeframe '{timeframe}'.")
            names = [only] if only else [s.name for s in mt5.symbols_get() or [] if is_fx_or_metal(s.currency_base, s.currency_profit)]
            for name in names:
                rates = mt5.copy_rates_from_pos(name, frame_code, 1, count) if mt5.symbol_select(name, True) else None
                if rates is None or len(rates) < 700:
                    self.stderr.write(f"{name}: skipped, not enough history")
                    continue
                sets.append((name, timeframe, "mt5", pd.DataFrame({"close": rates["close"]},
                                                                  index=pd.to_datetime(rates["time"], unit="s"))))
        finally:
            mt5.shutdown()
        if not sets:
            raise CommandError("No forex or metal history found on this broker.")
        self.stdout.write(f"Evaluating {len(sets)} symbols...")
        return sets
