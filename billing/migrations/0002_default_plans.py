from django.db import migrations

# Placeholder prices in Kenyan shillings. Change them in the Django admin under Billing > Plans.
PLANS = [
    ("regular", "Regular", "regular", 500, 1, "Models, your agent and Telegram alerts", [
        "Your pre-filled agent and Telegram alerts", "Logistic regression and gradient boosting models", "2 broker accounts",
        "Full signal history, data warehouse and explorer"]),
    ("vip", "VIP", "vip", 1500, 2, "Deeper analysis for serious testing", [
        "Everything in Regular", "Regime-filtered model", "5 broker accounts", "Signal mining, performance and trade log"]),
    ("vvip", "VVIP", "vvip", 3000, 3, "The full research toolkit", [
        "Everything in VIP", "Quantum models (simulated)", "10 broker accounts", "Research lab and CSV exports"]),
]


def create_plans(apps, schema_editor):
    Plan = apps.get_model("billing", "Plan")
    for code, name, role, price, sort, tagline, features in PLANS:
        Plan.objects.get_or_create(code=code, defaults={
            "name": name, "role": role, "price_kes": price, "sort": sort, "tagline": tagline, "features": "\n".join(features)})


def remove_plans(apps, schema_editor):
    apps.get_model("billing", "Plan").objects.filter(code__in=[p[0] for p in PLANS]).delete()


class Migration(migrations.Migration):
    dependencies = [("billing", "0001_initial")]
    operations = [migrations.RunPython(create_plans, remove_plans)]
