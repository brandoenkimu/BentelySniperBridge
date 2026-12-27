from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("api/v1/", include("trading.api_urls")),
    path("telegram/", include("telegram_bot.urls")),
    path("", include("billing.urls")),
    path("", include("core.urls")),
]
