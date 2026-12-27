import random
from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from accounts.models import User
from trading import warehouse
from trading.models import BrokerAccount, EquitySnapshot, PriceBar, Signal, Trade, WatchedSymbol

SYMBOLS = {"EURUSD": 1.085, "GBPUSD": 1.27, "XAUUSD": 2650.0}


class Command(BaseCommand):
    help = "Create sample users, demo broker accounts and sample warehouse data to explore the dashboard."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Allow seeding when DEBUG is off.")

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Refusing to seed sample data outside DEBUG. Use --force if you really mean it.")
        rng = random.Random(7)
        now = timezone.now().replace(minute=0, second=0, microsecond=0)

        users = {}
        for role in ("starter", "regular", "vip", "vvip", "admin"):
            user, created = User.objects.get_or_create(
                username=f"demo_{role}",
                defaults={"email": f"demo_{role}@example.com", "role": role, "accepted_terms": True},
            )
            if created:
                user.set_password("Demo-pass-123")
                user.save()
            users[role] = user

        for symbol in SYMBOLS:
            WatchedSymbol.objects.get_or_create(symbol=symbol, timeframe="H1", defaults={"enabled": True})

        # Sample price bars (a random walk) and platform-wide sample signals.
        all_bars = {}
        for symbol, price in SYMBOLS.items():
            bars = []
            for i in range(300, 0, -1):
                opened = price
                price = opened * (1 + rng.gauss(0, 0.0006))
                bars.append(PriceBar(
                    symbol=symbol, timeframe="H1", time=now - timedelta(hours=i), open=opened, close=price,
                    high=max(opened, price) * (1 + abs(rng.gauss(0, 0.0002))),
                    low=min(opened, price) * (1 - abs(rng.gauss(0, 0.0002))),
                ))
            PriceBar.objects.bulk_create(bars, ignore_conflicts=True)
            all_bars[symbol] = bars

        def make_signals(bars, account=None, count=150):
            made = []
            for bar in bars[-count - 1:-1]:  # leave the last bar so the final signal can be scored
                roll = rng.random()
                direction = "hold" if roll < 0.5 else ("buy" if roll < 0.75 else "sell")
                prob = {"hold": rng.uniform(0.45, 0.55), "buy": rng.uniform(0.6, 0.72), "sell": rng.uniform(0.28, 0.4)}[direction]
                made.append(Signal(account=account, symbol=bar.symbol, timeframe="H1", direction=direction,
                                   probability_up=prob, price=bar.close, bar_time=bar.time))
            Signal.objects.bulk_create(made)
            for s in made:
                s.created_at = s.bar_time + timedelta(hours=1, seconds=5)
            Signal.objects.bulk_update(made, ["created_at"])

        if not Signal.objects.exists():
            for bars in all_bars.values():
                make_signals(bars)

        # Demo broker accounts with equity history.
        plan = [("vvip", "Main demo", "MetaQuotes", 10000.0), ("vvip", "Cent test", "MetaQuotes", 1000.0),
                ("vip", "Swing demo", "MetaQuotes", 5000.0), ("regular", "First demo", "MetaQuotes", 2500.0)]
        for n, (role, label, broker, start) in enumerate(plan):
            if BrokerAccount.objects.filter(user=users[role], label=label).exists():
                continue
            token, token_hash, prefix = BrokerAccount.new_token()
            account = BrokerAccount.objects.create(
                user=users[role], label=label, broker=broker, server="MetaQuotes-Demo", login=str(117327951 + n),
                token_hash=token_hash, token_prefix=prefix, leverage=500, currency="USD" if n != 1 else "USC",
                last_seen=timezone.now() if n == 0 else None,
            )
            equity, snaps = start, []
            for i in range(14 * 6, 0, -1):
                equity *= 1 + rng.gauss(0.0001, 0.0018)
                snaps.append(EquitySnapshot(account=account, balance=start, equity=round(equity, 2), open_positions=rng.choice([0, 0, 1])))
            EquitySnapshot.objects.bulk_create(snaps)
            for i, snap in enumerate(snaps):
                snap.created_at = now - timedelta(hours=4 * (len(snaps) - i))
            EquitySnapshot.objects.bulk_update(snaps, ["created_at"])
            account.balance, account.equity = start, snaps[-1].equity
            account.save(update_fields=["balance", "equity"])
            if n == 0:
                make_signals(all_bars["EURUSD"], account=account, count=80)
                for k in range(6):
                    sym = rng.choice(list(SYMBOLS))
                    bar = all_bars[sym][-10 - k * 20]
                    Trade.objects.create(account=account, symbol=sym, side=rng.choice(["buy", "sell"]), volume=0.1,
                                         entry_price=bar.close, stop_loss=bar.close * 0.998, ticket=900000 + k, mode="demo")

        scored = warehouse.evaluate_signals()
        self.stdout.write(self.style.SUCCESS(f"Sample data ready. {scored} signals scored."))
        self.stdout.write("Log in as demo_starter, demo_regular, demo_vip, demo_vvip or demo_admin. Password: Demo-pass-123")
