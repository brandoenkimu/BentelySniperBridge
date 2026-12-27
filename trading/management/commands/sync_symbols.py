from django.core.management.base import BaseCommand, CommandError

from trading.models import WatchedSymbol
from trading.mt5_client import MT5Client, MT5Error
from trading.symbols import tradable_forex_symbols


class Command(BaseCommand):
    help = "Import tradable forex symbols from your MT5 demo terminal (disabled by default)."

    def add_arguments(self, parser):
        parser.add_argument("--timeframe", default="H1")

    def handle(self, *args, **options):
        try:
            client = MT5Client()
            client.connect()
            try:
                names = tradable_forex_symbols(client.list_symbols())
            finally:
                client.shutdown()
        except MT5Error as exc:
            raise CommandError(str(exc)) from exc

        created = 0
        for name in names:
            _, new = WatchedSymbol.objects.get_or_create(symbol=name, timeframe=options["timeframe"])
            created += new
        self.stdout.write(f"{len(names)} symbols found, {created} new. Enable them in the Django admin.")
