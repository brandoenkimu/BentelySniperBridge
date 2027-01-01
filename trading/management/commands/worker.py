"""Runs what the website's control panel asks for. Keep it running on the MT5 computer: python manage.py worker"""
import subprocess
import sys
import tempfile
import time

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.utils import timezone

from core.models import ControlJob, WorkerState


def command_for(job):
    """A fixed command list per kind: nothing from the website is ever run through a shell."""
    if job.kind == "agent":
        return [sys.executable, "-u", "bridge_agent/agent.py", "--interval", str(job.interval)]
    if job.kind == "voter":
        return [sys.executable, "-u", "mt5/voter.py", job.symbol]
    args = [sys.executable, "-u", "manage.py", "train_models", "--broker", "--timeframe", job.timeframe, "--publish"]
    return args + (["--symbol", job.symbol] if job.symbol else [])


def broker_symbols():
    try:
        import MetaTrader5 as mt5

        from trading.management.commands.train_models import is_fx_or_metal

        if not mt5.initialize():
            return ""
        return ",".join(sorted(s.name for s in mt5.symbols_get() or [] if is_fx_or_metal(s.currency_base, s.currency_profit)))
    except ImportError:
        return ""


def tail(handle):
    handle.seek(0)
    return handle.read()[-4000:]


class Command(BaseCommand):
    help = "Carry out control panel jobs (training, agent, voter)."

    def handle(self, *args, **options):
        running = {}  # job id -> (process, log file)
        ControlJob.objects.filter(status__in=("running", "stopping")).update(status="stopped")
        state = WorkerState.objects.first() or WorkerState(last_seen=timezone.now())
        state.symbols = broker_symbols()
        self.stdout.write("Worker ready. Control it from the website's Control panel.")
        try:
            while True:
                try:
                    close_old_connections()
                    state.last_seen = timezone.now()
                    state.save()
                    self.tick(running)
                except Exception as exc:  # noqa: BLE001  (a dropped connection must not end the worker)
                    self.stderr.write(f"Retrying: {exc}")
                time.sleep(3)
        finally:
            for process, _ in running.values():
                process.terminate()

    def tick(self, running):
        for job in ControlJob.objects.filter(status="queued").order_by("created_at"):
            log = tempfile.TemporaryFile(mode="w+", errors="replace")
            process = subprocess.Popen(command_for(job), cwd=settings.BASE_DIR, stdout=log, stderr=subprocess.STDOUT)
            running[job.pk] = (process, log)
            job.status = "running"
            job.save(update_fields=["status"])
        for pk, (process, log) in list(running.items()):
            job = ControlJob.objects.filter(pk=pk).first()
            if job and job.status == "stopping":
                process.terminate()
                process.wait(timeout=10)
            code = process.poll()
            if job:
                if code is not None:
                    job.status = "stopped" if job.status == "stopping" else "done" if code == 0 else "failed"
                job.log = tail(log)
                job.save(update_fields=["status", "log"])
            log.seek(0, 2)
            if code is not None:
                del running[pk]
