from django.urls import path

from . import api

app_name = "api"

urlpatterns = [
    path("config", api.config, name="config"),
    path("heartbeat", api.heartbeat, name="heartbeat"),
    path("snapshot", api.snapshot, name="snapshot"),
    path("bars", api.bars, name="bars"),
    path("signals", api.signals, name="signals"),
    path("trades", api.trades, name="trades"),
    path("errors", api.errors, name="errors"),
]
