from django.urls import path

from . import views, views_broker, views_console, views_control, views_data, views_profile, views_tools

app_name = "core"

# Information pages rendered from core/content.py. URL name = slug with "/" and "-" as "_".
INFO_SLUGS = [
    "features", "how-it-works", "markets", "technology", "telegram-bot",
    "technology/models", "technology/data-warehouse", "technology/evaluation", "technology/quantum",
    "technology/ai-assistant", "technology/bridge-api", "technology/security",
    "access", "about", "faq", "risk", "terms", "privacy",
]

urlpatterns = [
    path("", views.landing, name="landing"),
    path("contact/", views.contact, name="contact"),
    path("subscribe/", views.subscribe, name="subscribe"),
    path("risk-calculator/", views.risk_calculator, name="risk_calculator"),
    # Members
    path("dashboard/", views.dashboard, name="dashboard"),
    path("signals/", views.signals, name="signals"),
    path("signals/export.csv", views.signals_csv, name="signals_csv"),
    path("profile/", views_profile.profile, name="profile"),
    path("profile/password/", views_profile.password, name="password"),
    path("profile/telegram/connect/", views_profile.telegram_connect, name="telegram_connect"),
    path("profile/telegram/unlink/", views_profile.telegram_unlink, name="telegram_unlink"),
    path("profile/delete/", views_profile.delete_account, name="delete_account"),
    path("downloads/", views_tools.downloads, name="downloads"),
    path("downloads/agent/<int:pk>/", views_tools.agent_download, name="agent_download"),
    path("models/", views_tools.models_page, name="models"),
    path("models/runs/<int:pk>/publish/", views_tools.model_run_publish, name="model_run_publish"),
    path("errors/", views_tools.errors, name="errors"),
    path("errors/<int:pk>/toggle/", views_tools.error_toggle, name="error_toggle"),
    path("errors/<int:pk>/delete/", views_tools.error_delete, name="error_delete"),
    path("sw.js", views.service_worker),
    path("setup-guide/", views.setup_guide, name="setup_guide"),
    path("performance/", views.performance, name="performance"),
    path("trade-log/", views.trade_log, name="trade_log"),
    path("watchlist/", views.watchlist, name="watchlist"),
    path("research-lab/", views.research_lab, name="research_lab"),
    # Broker accounts
    path("brokers/", views_broker.brokers, name="brokers"),
    path("brokers/<int:pk>/", views_broker.broker_detail, name="broker_detail"),
    path("brokers/<int:pk>/token/", views_broker.broker_rotate, name="broker_rotate"),
    path("brokers/<int:pk>/delete/", views_broker.broker_delete, name="broker_delete"),
    # Warehouse
    path("warehouse/", views_data.warehouse_overview, name="warehouse"),
    path("warehouse/explorer/", views_data.explorer, name="explorer"),
    path("warehouse/mining/", views_data.mining, name="mining"),
    path("warehouse/export/<str:table>.csv", views_data.export_csv, name="export_csv"),
    # Admin
    path("sessions/", views_control.my_sessions, name="sessions"),
    path("sessions/end/", views_control.end_session, name="end_session"),
    path("control/", views_control.control, name="control"),
    path("control/action/", views_control.control_action, name="control_action"),
    path("notifications/", views_console.notifications, name="notifications"),
    path("console/announce/", views_console.announce, name="announce"),
    path("console/", views_console.console, name="console"),
    path("console/symbols/save/", views_console.symbol_save, name="symbol_save"),
    path("console/users/<int:user_id>/toggle/", views_console.user_toggle, name="user_toggle"),
    path("console/plans/<int:pk>/save/", views_console.plan_save, name="plan_save"),
    path("console/plans/assign/", views_console.plan_assign, name="plan_assign"),
    path("console/<str:tab>/", views_console.console, name="console_tab"),
    path("admin-overview/", views.admin_overview, name="admin_overview"),
    path("manage-users/", views.manage_users, name="manage_users"),
    path("manage-users/<int:user_id>/role/", views.set_role, name="set_role"),
]
urlpatterns += [
    path(f"{slug}/", views.info_page, {"slug": slug}, name=slug.replace("/", "_").replace("-", "_"))
    for slug in INFO_SLUGS
]
