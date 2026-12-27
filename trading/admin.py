from django.contrib import admin

from .models import BrokerAccount, DailyBaseline, EquitySnapshot, ModelRun, PriceBar, Signal, Trade, WatchedSymbol


@admin.register(Signal)
class SignalAdmin(admin.ModelAdmin):
    list_display = ("symbol", "timeframe", "direction", "probability_up", "price", "created_at")
    list_filter = ("direction", "symbol", "timeframe")


@admin.register(Trade)
class TradeAdmin(admin.ModelAdmin):
    list_display = ("symbol", "side", "volume", "entry_price", "stop_loss", "ticket", "mode", "created_at")
    list_filter = ("side", "symbol", "mode")


@admin.register(DailyBaseline)
class DailyBaselineAdmin(admin.ModelAdmin):
    list_display = ("day", "start_equity")


@admin.register(WatchedSymbol)
class WatchedSymbolAdmin(admin.ModelAdmin):
    list_display = ("symbol", "timeframe", "model", "enabled")
    list_filter = ("enabled", "timeframe", "model")
    list_editable = ("model", "enabled")
    search_fields = ("symbol",)


@admin.register(BrokerAccount)
class BrokerAccountAdmin(admin.ModelAdmin):
    list_display = ("label", "user", "broker", "server", "login", "last_seen", "is_active")
    list_filter = ("is_active", "broker")
    search_fields = ("label", "login", "user__username")
    readonly_fields = ("token_hash", "token_prefix")


@admin.register(EquitySnapshot)
class EquitySnapshotAdmin(admin.ModelAdmin):
    list_display = ("account", "balance", "equity", "open_positions", "created_at")


@admin.register(PriceBar)
class PriceBarAdmin(admin.ModelAdmin):
    list_display = ("symbol", "timeframe", "time", "close")
    list_filter = ("symbol", "timeframe")


@admin.register(ModelRun)
class ModelRunAdmin(admin.ModelAdmin):
    list_display = ("created_at", "model", "symbol", "timeframe", "signals", "hit_rate", "verdict", "published")
    list_filter = ("model", "verdict", "published")
    list_editable = ("published",)
