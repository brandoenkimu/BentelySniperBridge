"""Every platform feature, grouped, with the lowest role that unlocks it.

The dashboard renders this list so members can see what exists and what is locked.
"""
from accounts.permissions import ROLE_LABELS, ROLE_RANK, user_rank

FEATURES = [
    {"group": "Monitor", "title": "Dashboard", "icon": "bi-speedometer2", "route": "core:dashboard", "min": "starter", "text": "Your command centre."},
    {"group": "Monitor", "title": "Signals", "icon": "bi-activity", "route": "core:signals", "min": "starter", "text": "Model signals. Regular and above see full history and filters."},
    {"group": "Monitor", "title": "Broker accounts", "icon": "bi-plug", "route": "core:brokers", "min": "starter", "text": "Register demo accounts and connect the bridge agent."},
    {"group": "Monitor", "title": "Plans and billing", "icon": "bi-credit-card", "route": "billing:home", "min": "starter", "text": "Pay with M-Pesa and see your plan."},
    {"group": "Data", "title": "Models", "icon": "bi-cpu", "route": "core:models", "min": "regular", "text": "Classical and quantum models, tested honestly."},
    {"group": "Data", "title": "Data warehouse", "icon": "bi-database", "route": "core:warehouse", "min": "regular", "text": "Tables, freshness and the star schema."},
    {"group": "Data", "title": "Data explorer", "icon": "bi-table", "route": "core:explorer", "min": "regular", "text": "Filter signals, trades, snapshots and bars."},
    {"group": "Data", "title": "Signal mining", "icon": "bi-bezier2", "route": "core:mining", "min": "vip", "text": "Hit rates with confidence intervals."},
    {"group": "Research", "title": "Performance", "icon": "bi-bar-chart-line", "route": "core:performance", "min": "vip", "text": "Signal counts and activity by symbol."},
    {"group": "Research", "title": "Trade log", "icon": "bi-journal-text", "route": "core:trade_log", "min": "vip", "text": "Demo orders recorded by the platform."},
    {"group": "Research", "title": "Watchlist", "icon": "bi-eye", "route": "core:watchlist", "min": "vip", "text": "Symbols and timeframes being scored."},
    {"group": "Research", "title": "Research lab", "icon": "bi-lightbulb", "route": "core:research_lab", "min": "vvip", "text": "Evaluation checklist and experiments."},
    {"group": "Research", "title": "CSV export", "icon": "bi-download", "route": "core:signals_csv", "min": "vvip", "text": "Take your signal data with you."},
    {"group": "Tools", "title": "Risk calculator", "icon": "bi-calculator", "route": "core:risk_calculator", "min": "starter", "text": "Will your account size work?"},
    {"group": "Tools", "title": "Downloads", "icon": "bi-box-arrow-down", "route": "core:downloads", "min": "regular", "text": "Your personal agent, pre-filled."},
    {"group": "Tools", "title": "Setup guide", "icon": "bi-wrench-adjustable", "route": "core:setup_guide", "min": "regular", "text": "Connect the agent in minutes."},
    {"group": "Tools", "title": "Profile and Telegram", "icon": "bi-person-gear", "route": "core:profile", "min": "starter", "text": "Details, password, one-tap Telegram."},
    {"group": "Admin", "title": "Admin overview", "icon": "bi-shield-lock", "route": "core:admin_overview", "min": "admin", "text": "Platform totals."},
    {"group": "Admin", "title": "Error tracker", "icon": "bi-bug", "route": "core:errors", "min": "admin", "text": "Every error, grouped and counted."},
    {"group": "Admin", "title": "Manage users", "icon": "bi-people", "route": "core:manage_users", "min": "admin", "text": "Change access levels."},
]


def grouped_features(user):
    rank = user_rank(user)
    groups = {}
    for feature in FEATURES:
        item = dict(feature, unlocked=rank >= ROLE_RANK[feature["min"]], min_label=ROLE_LABELS[feature["min"]])
        groups.setdefault(feature["group"], []).append(item)
    return list(groups.items())
