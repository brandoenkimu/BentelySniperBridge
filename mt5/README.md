# BentelySniperEA

1. Copy `BentelySniperEA.mq5` to MT5 `File > Open Data Folder > MQL5/Experts`, open in MetaEditor, press F7.
2. MT5 `Tools > Options > Expert Advisors`: tick "Allow WebRequest" and add `https://bentelysniperbridge.vercel.app`.
3. On the website open Broker accounts, add the account and copy its token.
4. Drag the EA onto a chart, paste the token in `InpToken`, enable Algo Trading.

- Demo first. Live needs `InpAllowLive=true`, and `ALLOW_LIVE_TRADING=1` in Vercel to record live trades.
- Website signals come from the Python agent. Run it with `MT5_EXECUTION_ENABLED=0` so only the EA trades.
- Subscribers: give them only the compiled `.ex5`, never the `.mq5` (the plan check can be removed from source).
