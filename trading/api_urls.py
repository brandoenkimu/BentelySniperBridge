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
    path("ea/feed", api.ea_feed, name="ea_feed"),
    path("events", api.events, name="events"),
    path("closes", api.closes, name="closes"),
    path("errors", api.errors, name="errors"),
]
