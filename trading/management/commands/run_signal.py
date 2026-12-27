from django.core.management.base import BaseCommand, CommandError

from trading.mt5_client import MT5Error
from trading.services import run_cycle, run_watchlist


class Command(BaseCommand):
    help = "Run model cycles on a demo account. Use cron or Task Scheduler to repeat."

    def add_arguments(self, parser):
        parser.add_argument("--symbol", default="EURUSD")
        parser.add_argument("--timeframe", default="H1")
        parser.add_argument("--all", action="store_true", help="Run every enabled watched symbol.")

    def handle(self, *args, **options):
        try:
            if options["all"]:
                for item, signal, trade, error in run_watchlist():
                    if error:
                        self.stderr.write(f"{item.symbol} {item.timeframe}: {error}")
                    else:
                        self.stdout.write(
                            f"{signal.symbol} {signal.timeframe} {signal.direction.upper()} "
                            f"P(up)={signal.probability_up:.3f}" + (f" | order {trade.ticket}" if trade else "")
                        )
                return
            signal, trade = run_cycle(options["symbol"], options["timeframe"])
        except MT5Error as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(
            f"Signal: {signal.symbol} {signal.timeframe} {signal.direction.upper()} "
            f"P(up)={signal.probability_up:.3f}"
        )
        self.stdout.write(f"Demo order placed: ticket {trade.ticket}" if trade else "No order placed.")
