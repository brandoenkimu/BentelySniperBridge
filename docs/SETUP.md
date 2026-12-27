# Setup: GitHub, Supabase, Google, Telegram, M-Pesa, MetaTrader 5

Commands are for Windows PowerShell, run in the project folder.

## 1. Push the whole project to GitHub
Do NOT use `echo ... >> README.md` (it appends to your README) or `git add README.md` (it uploads one file only).
```powershell
git init
git add .
git status        # .env, db.sqlite3 and Sniper/ must NOT be listed
git commit -m "first commit"
git branch -M main
git remote add origin https://github.com/brandoenkimu/BentelySniperBridge.git
git push -u origin main
```
If `remote origin already exists`: `git remote set-url origin <url>`. If push is rejected because the GitHub repo already
has files: `git pull --rebase origin main`, then push again.

## 2. Fresh database on Supabase
1. supabase.com: New project, note the database password.
2. Press **Connect**, copy the **Transaction pooler** string (port 6543).
3. In `.env`: `DATABASE_URL=postgresql://postgres.PROJECTREF:PASSWORD@...pooler.supabase.com:6543/postgres`
   (encode special characters in the password: `@` is `%40`, `#` is `%23`, `/` is `%2F`).
```powershell
Remove-Item db.sqlite3 -ErrorAction SilentlyContinue   # the old local data
python manage.py migrate
python manage.py createsuperuser                        # your first real admin
```
Do not run `seed_demo` on this database: it creates sample users with a public password.

## 3. Website address
Set `SITE_URL=https://your-public-address` (no trailing slash). With `DJANGO_DEBUG=0` also set `DJANGO_SECRET_KEY`
(`python -c "import secrets; print(secrets.token_urlsafe(50))"`), and for a custom domain `DJANGO_ALLOWED_HOSTS`
and `DJANGO_CSRF_TRUSTED_ORIGINS`. On your host, add the same names as environment variables.

## 4. Sign in with Google
Google Cloud Console: APIs & Services, Credentials, Create OAuth client ID, **Web application**.
Authorised JavaScript origins: `http://localhost:8000`, `http://localhost` and your live address.
Put the client ID in `GOOGLE_CLIENT_ID`. No secret is needed.

## 5. Telegram
1. @BotFather, `/newbot`. Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_USERNAME` (without @).
2. `python -c "import secrets; print(secrets.token_urlsafe(32))"` gives `TELEGRAM_WEBHOOK_SECRET`.
3. On your PC (no public site yet): `python manage.py telegram_poll`
4. Live site: `python manage.py telegram_setup --site-url https://your-public-address`

Users only press **Connect Telegram** in their profile, then **Start**. No chat IDs.

## 6. M-Pesa (Daraja)
1. developer.safaricom.co.ke: create a sandbox app with Lipa na M-Pesa. Copy the consumer key and secret.
2. `.env`: `MPESA_ENV=sandbox`, `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, and `MPESA_CALLBACK_SECRET`
   (any long random string). Sandbox shortcode and passkey are filled in automatically.
3. The callback needs a public https `SITE_URL`. The payment page also asks Safaricom for the status itself.
4. Set your real prices in `/admin/` under Billing, Plans (500, 1500, 3000 are placeholders).
5. Going live needs Safaricom's go-live approval, then `MPESA_ENV=production`, your own shortcode and passkey.

## 7. BRIDGE_URL, BRIDGE_TOKEN and trading with MT5
Easiest: log in, add your **demo** account under Brokers, open **Downloads**, press Download. The zip already holds
`BRIDGE_URL` and `BRIDGE_TOKEN`. Open its `.env`, type your MT5 demo password, double-click `start.bat`
with MetaTrader 5 open. (A paid plan, or a level granted by an admin, is required.)

- Signals only by default. For demo orders set `MT5_EXECUTION_ENABLED=1` in that `.env` and allow algo trading in MT5.
- Enable symbols in `/admin/`, Watched symbols, and choose the model for each.
- Live accounts are refused by design.

## 8. Models
```powershell
python manage.py train_models --synthetic --publish
python manage.py train_models --symbol EURUSD --timeframe H1 --publish   # after the agent has uploaded bars
```

## Before charging real people
Selling access to trading signals can require a licence (in Kenya, ask the Capital Markets Authority or a lawyer).
Replace the placeholder terms and privacy text.
