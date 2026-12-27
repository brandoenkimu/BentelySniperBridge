# BentelySniperBridge agent

Runs on your own Windows PC or VPS beside MetaTrader 5 (demo account open and logged in).

```powershell
pip install -r requirements.txt
copy .env.example .env      # then open .env and fill it in
python agent.py --once      # one cycle, then exit
python agent.py --interval 300   # repeat every 5 minutes
```

- `.env` holds `BRIDGE_URL`, `BRIDGE_TOKEN` (shown once on your Broker accounts page) and your MT5 demo login. Real environment variables, if set, win over the file.
- Your broker password stays on this machine. Only account numbers, bars, signals, trades and snapshots are sent.
- The agent refuses any account that is not a demo account, and the website rejects live trades.
- Orders are placed only if `MT5_EXECUTION_ENABLED=1`.
- `strategy.py` and `risk.py` are copies of the files in the website's `trading` app; a test keeps them identical.
