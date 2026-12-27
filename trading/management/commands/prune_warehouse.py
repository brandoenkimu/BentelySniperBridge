from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from trading.models import EquitySnapshot, PriceBar


class Command(BaseCommand):
    help = "Delete old account snapshots and price bars to keep the warehouse small."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=90)

    def handle(self, *args, **options):
        cutoff = timezone.now() - timedelta(days=options["days"])
        snaps, _ = EquitySnapshot.objects.filter(created_at__lt=cutoff).delete()
        bars, _ = PriceBar.objects.filter(time__lt=cutoff).delete()
        self.stdout.write(f"Deleted {snaps} snapshots and {bars} bars older than {options['days']} days.")
