# BentelySniperBridge

Django platform for testing machine-learning trading signals on MetaTrader 5 **demo** accounts: accounts with Google
sign-in, M-Pesa plans, one-tap Telegram, a downloadable agent, data warehouse, classical and simulated quantum models,
and an admin error tracker. It does not promise profit or accuracy.

```powershell
py -3.12 -m venv Sniper
Sniper\Scripts\activate
pip install -r requirements-dev.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

All setup (GitHub, Supabase, Google, Telegram, M-Pesa, MT5): **[docs/SETUP.md](docs/SETUP.md)**.
Research and evidence gates: `docs/RESEARCH_AND_ROADMAP.md`. Tests: `python manage.py test`.
