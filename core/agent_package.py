"""Builds the personal agent zip: the agent code plus a ready-filled .env and a start script."""
import io
import zipfile
from pathlib import Path

from django.conf import settings

AGENT_FILES = ["agent.py", "strategy.py", "risk.py", "quantum.py", "mlmodels.py", "modelinfo.py", "requirements.txt"]

START_BAT = """@echo off
cd /d "%~dp0"
if not exist ".venv\\Scripts\\python.exe" (
  echo Setting up a private Python environment. This only happens once...
  py -3 -m venv .venv || python -m venv .venv
)
call ".venv\\Scripts\\activate.bat"
pip install -q -r requirements.txt
python agent.py
pause
"""

README = """BentelySniperBridge agent for {label}

1. Open MetaTrader 5 and log in to your DEMO account {login} ({server}).
2. Open the file ".env" in Notepad and type your demo account password after MT5_PASSWORD=
   (The password stays on this computer. It is never sent anywhere.)
3. Double-click start.bat. The first run installs what it needs (a few minutes).
4. Go back to the website. Your account shows Online.

Orders are only placed on demo accounts, and only if MT5_EXECUTION_ENABLED=1 in .env.
Keep this folder private: the token in .env lets anyone upload data as your account.
"""


def build_agent_zip(account, token, site_url):
    root = Path(settings.BASE_DIR) / "bridge_agent"
    env = (
        f"BRIDGE_URL={site_url}\nBRIDGE_TOKEN={token}\n"
        f"MT5_LOGIN={account.login}\nMT5_SERVER={account.server}\nMT5_PASSWORD=\nMT5_EXECUTION_ENABLED=0\n"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as bundle:
        for name in AGENT_FILES:
            bundle.write(root / name, name)
        bundle.writestr(".env", env)
        bundle.writestr("start.bat", START_BAT.replace("\n", "\r\n"))
        bundle.writestr("README.txt", README.format(label=account.label, login=account.login, server=account.server))
    return buffer.getvalue()
