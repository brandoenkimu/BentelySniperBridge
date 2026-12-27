# BentelySniperBridge: research findings and roadmap

Prepared December 2026. This document turns the original brief into what is feasible,
what is built in this repository, and what must be proven before any live use.

## 1. Verdict on each requirement

| Requirement | Verdict | Status in this repo |
| --- | --- | --- |
| Python ML bot that trades through MetaTrader 5 | Feasible | Built: logistic baseline, MT5 bridge, demo-only guard |
| Professional site with roles (client, admin, VIP, VVIP, regular, starter) | Feasible | Built: 6 levels, 11 public pages, 11 member pages |
| Link to a Telegram bot | Feasible | Built: webhook, alerts, `/start`, `/status` with allow-list |
| "Very accurate for all timeframes" | Not achievable as worded | Each symbol and timeframe is scored and evaluated separately |
| Trade from accounts as small as $10 | Only on cent or micro accounts | Risk calculator, minimum-lot check, skip rule (tested) |
| Adapt to every pair any broker provides | Feasible, needs per-symbol validation | `sync_symbols`, watchlist, `run_signal --all` (tested with a fake client) |
| Integrated with AI | Feasible | Baseline built. Boosting, regime filter and LLM reporting are next |
| Quantum | Research only | No practical advantage demonstrated for trading that we know of |
| "Proven to make profits" | Cannot be claimed in advance | Replaced by evidence gates (section 6) |

## 2. Why "proven profits on every timeframe" cannot be promised

- EU national regulators found that 74% to 89% of retail CFD accounts typically lose money, and EU rules
  make each provider publish its own loss percentage. Leverage speeds up losses.
- The 2026 OFR benchmark found asset returns close to unforecastable across method families.
- A 918-run comparison (arXiv 2603.16886) found random seeds can matter as much as architecture,
  so a single good run is weak evidence.
- Models built for temporal structure can beat linear baselines on risk-adjusted terms
  (arXiv 2601.03802 and 2603.01820 context), but costs can erase the gain.

Consequence: the site never states returns, accuracy or "proven" results, and every page
carries the risk disclosure.

## 3. Small accounts ($10 and up)

- Standard accounts usually have a 0.01 lot minimum. At $10 with a 1% rule you risk $0.10,
  but a normal stop at 0.01 lot loses far more, so the minimum lot forces roughly 10% risk.
- Cent accounts show the balance in cents (for one broker, a $10 deposit appears as 1,000 USC and 1.00 cent lot is about 0.01 standard lot), so the same
  rule becomes workable. Not every broker offers them on MT5.
- Built: `position_size()` returns 0 when the minimum lot would break the rule, and the
  bridge skips the trade. The public risk calculator shows the same arithmetic.
- Even then, spread is a larger share of a tiny account's expected move.

## 4. Adapting to all pairs and brokers

- Brokers rename symbols (EURUSDm, EURUSD.r) and keep different lists and lot rules.
- `python manage.py sync_symbols` reads `symbols_get()` from your terminal and stores tradable
  Forex-path symbols in a watchlist, disabled by default.
- An administrator enables symbols; `run_signal --all` scores each enabled symbol and timeframe.
- Orders use `order_check` before `order_send`, and lot rules come from the broker's symbol info.
- Each symbol needs its own out-of-sample evidence. A model that works on one pair says little about another.

## 5. AI and quantum

Order of work, cheapest and most evidence-backed first:

1. Logistic baseline (built) to prove the pipeline.
2. LightGBM or XGBoost with richer features. Strong, cheap, hard to beat.
3. Regime filter: stand aside when volatility or trend state gives the model no edge.
4. Sequence models (LSTM, temporal transformers): try only if they beat 2 and 3 net of costs across seeds.
5. LLM assistant for summaries and explanations, never for trade decisions.
6. Quantum ML: track the literature, do not build trading on it.

## 6. Evidence gates before any live money

All gates must pass, in order, for each symbol and timeframe:

1. Walk-forward results positive after spread, commission and slippage.
2. Results survive doubling the spread.
3. Stable across several random seeds and at least three market regimes.
4. The number of variants tried is recorded and adjusted for.
5. At least three months of demo forward-testing that tracks the backtest.
6. Maximum drawdown and daily loss limits set in advance, with a written stop rule.
7. Only then: live trading at the smallest size, with every limit unchanged.

## 7. Regulation and safety (read before charging anyone)

- Selling signals, copy trading or managing other people's money can require a licence.
- In Kenya, the Capital Markets Authority licenses online forex brokers and money managers under the Capital Markets
  (Online Foreign Exchange Trading) Regulations, 2017, and the Central Bank licenses forex dealers. The CMA has repeatedly warned about unlicensed
  platforms; the DCI has warned about fake profits in flashy forex and crypto schemes. Verify any broker on the regulator's register.
- Never store broker passwords in the website database. In this build they stay in environment variables on the machine running MT5.
- Do not market with return claims, testimonials or screenshots of profits.
- Replace the placeholder terms and privacy text with lawyer-reviewed versions.

## 8. Roadmap

| Phase | Work | Status |
| --- | --- | --- |
| 1 | Site, roles, Telegram, MT5 demo bridge, risk rules, watchlist, tests | Done |
| 2 | Data warehouse, outcome scoring, signal mining with confidence intervals | Done |
| 3 | Token API, broker-account registration and the agent, so the website can run on Vercel | Done |
| 4 | Walk-forward evaluation command that stores reports; LightGBM; regime filter | Next |
| 5 | Hardening: password reset email, two-factor sign-in, rate limiting, audit trail, backups | Next |
| 6 | Legal review, then a tiny-size live pilot only if every gate in section 6 has passed | Later |

## 9. Page and access map

Guests: Home, Features, How it works, Markets, Telegram bot, Risk calculator, Access levels, About, FAQ, Contact,
Risk, Terms, Privacy, Log in, Sign up, and nine Technology pages (overview, models, data warehouse, evaluation,
quantum, AI assistant, bridge and API, security, hosting on Vercel).

Starter: dashboard, 1 broker account, latest 10 signals, profile. Regular adds 2 accounts, full history, warehouse,
explorer and setup guide. VIP adds 5 accounts, signal mining, performance, trade log and watchlist. VVIP adds
10 accounts, the research lab and CSV exports. Admin adds the overview and user management.

## 10. Sources

- ESMA product intervention notice on CFDs: https://www.esma.europa.eu/sites/default/files/library/esma35-43-1135_notice_of_pi_decisions_on_cfds_and_binary_options.pdf
- FCA permanent CFD restrictions: https://fca.org.uk/news/press-releases/fca-confirms-permanent-restrictions-sale-cfds-and-cfd-options-retail-consumers
- OFR open benchmark for forecasting across financial markets (2026): https://www.financialresearch.gov/working-papers/2026/08/25/time-series-forecasting-methods-financial-markets/
- arXiv 2603.01820, 2603.16886 (2026 forecasting benchmarks)
- Quantum vs classical ML, arXiv 2601.03802: https://arxiv.org/abs/2601.03802
- Quantum computing in finance, literature review: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC13560872/
- Cent accounts on MT5 (PrimeXBT): https://primexbt.com/company-blog/introducing-cent-accounts-on-mt5-trade-live-markets-with-smaller-position-sizes/
- MQL5 Python integration: https://MQL5.com/en/docs/python_metatrader5 and https://mql5.com/ja/book/advanced/python/python_ordercheck_ordersend
- Kenya CMA warnings: https://www.the-star.co.ke/business/2026-04-21-kenyans-urged-to-vet-brokers-to-prevent-rise-in-scams and https://www.kenyans.co.ke/news/126996-cma-warns-kenyans-against-15-investment-platforms-over-unlawful-operations
- Kenya DCI on fake profits: https://allafrica.com/stories/202609280518.html
