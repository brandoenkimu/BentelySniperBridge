"""Copy for the information pages. Edit text here; templates need no changes.

Section kinds: cards, steps, text, table, faq, callout, cta, code, diagram.
Nothing here promises profit or accuracy: keep it that way.
"""

_WARN = "warn"
_INFO = "info"

PAGES = {
    "features": {
        "title": "Features",
        "eyebrow": "Product",
        "intro": "Everything is built to be tested before it is trusted.",
        "sections": [
            {"kind": "cards", "heading": "What is inside", "items": [
                {"icon": "bi-graph-up-arrow", "title": "ML signal engine", "text": "Probability-based buy, sell or hold signals from a model trained only on closed bars from the past."},
                {"icon": "bi-database", "title": "Data warehouse and mining", "text": "Bars, signals, trades and account snapshots in one schema. Signals are scored once the next bar closes, with honest confidence intervals.", "url": "core:technology_data_warehouse"},
                {"icon": "bi-plug", "title": "Connect your demo or real account", "text": "Register an account by number, get a token, and a small agent beside MetaTrader 5 pushes data here. Your password never leaves your machine.", "url": "core:technology_bridge_api"},
                {"icon": "bi-clock-history", "title": "Every timeframe, scored separately", "text": "M1 to MN1 are supported. Each symbol and timeframe is its own experiment, because an edge on one rarely carries to another."},
                {"icon": "bi-currency-exchange", "title": "Any pair your broker lists", "text": "Import the tradable symbols from your terminal, including broker suffixes, then switch on the ones you want."},
                {"icon": "bi-wallet2", "title": "Small-account aware", "text": "Position size is checked against the broker's minimum lot. If the smallest allowed trade breaks your risk rule, the bot skips it."},
                {"icon": "bi-shield-check", "title": "Hard risk limits", "text": "Per-trade risk, a daily loss stop and a cap on open positions are enforced in code, not left to discipline."},
                {"icon": "bi-telegram", "title": "One-tap Telegram", "text": "Press Connect Telegram, then Start. No codes or chat IDs to copy. Alerts follow your plan and your preferences."},
                {"icon": "bi-credit-card", "title": "Pay with M-Pesa", "text": "A prompt arrives on your phone. Enter your PIN and your plan switches on within seconds.", "url": "billing:pricing"},
                {"icon": "bi-box-arrow-down", "title": "A pre-filled agent", "text": "Download a zip with your settings already inside, add your MT5 password, and double-click start.bat."},
                {"icon": "bi-radar", "title": "Quantum models", "text": "A variational circuit and a quantum kernel, simulated exactly and tested like everything else.", "url": "core:technology_quantum"},
                {"icon": "bi-bug", "title": "Error tracking", "text": "Administrators see every error, grouped and counted, from the site, the agent, payments and Telegram."},
                {"icon": "bi-people", "title": "Role-based access", "text": "Guests, Starter, Regular, VIP, VVIP and Admin each see a different set of tools."},
            ]},
            {"kind": "callout", "tone": _WARN, "heading": "What we do not claim", "text": "No system can be accurate on every timeframe or guarantee profit. Backtest and demo results are simulated, and most retail CFD accounts lose money. See the risk disclosure."},
        ],
    },
    "how-it-works": {
        "title": "How it works",
        "eyebrow": "Product",
        "intro": "From price data to a scored, logged decision, in five checked steps.",
        "sections": [
            {"kind": "steps", "heading": "The cycle", "items": [
                {"title": "Sign up and choose a plan", "text": "Use your email or Google. Pay with M-Pesa to unlock models, your agent and Telegram alerts."},
                {"title": "Connect Telegram in one tap", "text": "Press the button, press Start in Telegram, done."},
                {"title": "Register your trading account", "text": "Just the account number and server. Never a password."},
                {"title": "Download your agent", "text": "A zip already filled in with your settings. Add your MT5 password locally and double-click start.bat."},
                {"title": "Signals flow in", "text": "The agent reads closed bars, runs your plan's models and pushes everything to your dashboard, where each signal is scored once the next bar closes."},
            ]},
            {"kind": "diagram", "heading": "Where each part runs", "template": "diagrams/architecture.html"},
            {"kind": "callout", "tone": _INFO, "heading": "Your password stays with you", "text": "The website only ever stores your account number and a hashed token. Orders are placed by the agent on your own machine, and only on demo accounts in this build."},
        ],
    },
    "markets": {
        "title": "Markets and pairs",
        "eyebrow": "Product",
        "intro": "Adapting to whatever your broker offers, and being honest about small accounts.",
        "sections": [
            {"kind": "text", "heading": "Pairs, metals and indices", "paragraphs": [
                "Brokers name and list symbols differently: EURUSD at one, EURUSDm or EURUSD.r at another. The sync command reads the symbols your own terminal offers and adds them to a watchlist, switched off by default. An administrator reviews the list and enables what to score.",
                "Each symbol and timeframe is its own experiment. A model that works on one pair says little about another.",
            ]},
            {"kind": "table", "heading": "Timeframes", "headers": ["Timeframe", "Typical use", "Honest note"], "rows": [
                ["M1 to M5", "Scalping", "Spread and commission dominate. Most strategies fail here."],
                ["M15 to M30", "Intraday", "Costs are still a large share of the average move."],
                ["H1 to H4", "Swing and day", "The best place to start testing."],
                ["D1 to W1", "Position", "Few signals, so you need long samples to judge anything."],
                ["MN1", "Long term", "Too few data points for machine learning."],
            ]},
            {"kind": "text", "heading": "Small accounts, including $10", "paragraphs": [
                "A standard account usually has a 0.01 lot minimum. On $10, a 1% risk rule means $0.10 at risk, which a normal stop-loss at the minimum lot cannot meet. Cent accounts, where the balance is shown in cents and lots are worth far less, make the arithmetic workable.",
                "Even then, a tiny account is sensitive to spread, and many brokers do not offer cent accounts on MT5. Use the risk calculator before choosing an account type.",
            ], "bullets": ["If the smallest allowed lot breaks your risk rule, the bot skips the trade instead of over-risking.", "Whether you can start with $10 depends on the broker and account type, not on this software."]},
            {"kind": "cta", "text": "Check your numbers", "label": "Open the risk calculator", "url": "core:risk_calculator"},
        ],
    },
    "technology": {
        "title": "Technology and AI",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "How data, models, execution and delivery fit together, and what is evidence versus ambition.",
        "sections": [
            {"kind": "cards", "heading": "Four layers", "items": [
                {"icon": "bi-database", "title": "Data warehouse", "text": "Bars, signals, trades and snapshots in one star schema, with outcomes scored once the next bar closes.", "url": "core:technology_data_warehouse"},
                {"icon": "bi-cpu", "title": "Models", "text": "Five working models: logistic, boosting, a regime-filtered ensemble and two simulated quantum models.", "url": "core:technology_models"},
                {"icon": "bi-plug", "title": "Bridge and API", "text": "A small agent beside MetaTrader 5 pushes data over HTTPS with a per-account token.", "url": "core:technology_bridge_api"},
                {"icon": "bi-shield-lock", "title": "Security", "text": "Hashed tokens, no broker passwords, opt-in real trading and role checks on every page.", "url": "core:technology_security"},
            ]},
            {"kind": "diagram", "heading": "Architecture", "template": "diagrams/architecture.html"},
            {"kind": "cards", "heading": "Go deeper", "items": [
                {"icon": "bi-clipboard-data", "title": "Evaluation", "text": "Walk-forward testing, costs and the gates before any live money.", "url": "core:technology_evaluation"},
                {"icon": "bi-radar", "title": "Quantum research", "text": "What quantum machine learning can and cannot do for trading today.", "url": "core:technology_quantum"},
                {"icon": "bi-chat-dots", "title": "AI assistant", "text": "Where language models help, and where they must not be used.", "url": "core:technology_ai_assistant"},
                {"icon": "bi-credit-card", "title": "Plans", "text": "What each plan unlocks, paid with M-Pesa.", "url": "billing:pricing"},
            ]},
            {"kind": "callout", "tone": _WARN, "heading": "About 'proven profits'", "text": "No published model has been shown to earn reliable retail profits after costs, and regulators report that most retail CFD accounts lose money. Treat every result as a hypothesis to test, not a promise."},
        ],
    },
    "technology/models": {
        "title": "Models",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "Five working models, one honest test for all of them.",
        "sections": [
            {"kind": "table", "heading": "The model catalogue", "headers": ["Model", "Family", "Unlocked by", "What it does"], "rows": [
                ["Logistic regression", "Classical", "Regular", "A fast, readable baseline on return, momentum and volatility features."],
                ["Gradient boosting", "Classical", "Regular", "Shallow boosted trees. A strong, cheap benchmark for tabular data."],
                ["Regime-filtered ensemble", "Classical", "VIP", "Averages logistic and boosting, and stands aside in unusually volatile markets."],
                ["Variational quantum classifier", "Quantum (simulated)", "VVIP", "A 4-qubit trainable circuit, trained with the parameter-shift rule."],
                ["Quantum kernel SVM", "Quantum (simulated)", "VVIP", "A support-vector machine whose kernel is the overlap of two quantum states."],
            ]},
            {"kind": "diagram", "heading": "From bars to a signal", "template": "diagrams/pipeline.html"},
            {"kind": "table", "heading": "Baseline features", "headers": ["Feature", "Meaning"], "rows": [
                ["ret1", "Log return of the last closed bar"],
                ["ret5", "Sum of the last five log returns"],
                ["vol20", "Standard deviation of the last 20 log returns"],
                ["mom20", "Price change over the last 20 bars"],
            ]},
            {"kind": "steps", "heading": "Training protocol", "items": [
                {"title": "Closed bars only", "text": "The forming candle is never used, so the model never sees a price that can still change."},
                {"title": "Label the next bar", "text": "The label for bar t is the sign of the return from t to t+1."},
                {"title": "Fit on the past", "text": "Only rows whose label already exists are used for training."},
                {"title": "Hold unless confident", "text": "A signal needs a probability above the threshold, otherwise the output is hold."},
            ]},
            {"kind": "callout", "tone": _INFO, "heading": "Leakage is tested", "text": "A unit test changes only future prices and checks that every feature for earlier bars stays identical. Another runs every model on many random price series and checks that the average hit rate is 50%, so the test itself is not biased."},
            {"kind": "cta", "text": "See how each model scores", "label": "Open the Models page", "url": "core:models"},
        ],
    },
    "technology/data-warehouse": {
        "title": "Data warehouse and mining",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "Everything the platform sees is stored once, scored later, and mined with honest statistics.",
        "sections": [
            {"kind": "diagram", "heading": "Star schema", "template": "diagrams/schema.html"},
            {"kind": "table", "heading": "Tables", "headers": ["Table", "Kind", "Holds"], "rows": [
                ["fact_signal", "Fact", "Direction, probability, price, bar time, and the outcome once known"],
                ["fact_trade", "Fact", "Demo orders with volume, entry and stop"],
                ["fact_equity", "Fact", "Balance and equity readings per account"],
                ["fact_bar", "Fact", "Closed candles per symbol and timeframe"],
                ["dim_account", "Dimension", "Registered demo accounts, by number only"],
                ["dim_symbol", "Dimension", "The watchlist of enabled symbols and timeframes"],
            ]},
            {"kind": "table", "heading": "How signals are mined", "headers": ["Measure", "Definition"], "rows": [
                ["Outcome", "Move from the signal price to the close of the next bar, before spread and commission"],
                ["Hit", "Buy followed by a rise, or sell followed by a fall. Holds are not scored"],
                ["Hit rate", "Hits divided by scored signals"],
                ["95% interval", "Wilson score interval, so small samples show wide ranges"],
                ["Verdict", "Needs 30 or more signals. The interval must clear 50% to say 'above chance'"],
            ]},
            {"kind": "text", "heading": "Retention and privacy", "bullets": [
                "You see platform-wide signals and your own. Administrators see everything.",
                "Account snapshots and bars older than your retention window can be pruned with one command.",
                "Deleting a broker account deletes its snapshots, signals and trades.",
            ]},
            {"kind": "callout", "tone": _WARN, "heading": "Mining many slices finds luck", "text": "Test enough symbol and timeframe combinations and some will look good by chance. Treat a green verdict as a lead to confirm out of sample, never as proof."},
        ],
    },
    "technology/evaluation": {
        "title": "Evaluation",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "How to tell an edge from a good-looking backtest.",
        "sections": [
            {"kind": "steps", "heading": "The method", "items": [
                {"title": "Walk-forward", "text": "Train on a window, test on the next unseen window, roll forward. Never shuffle time series."},
                {"title": "Charge costs", "text": "Apply spread, commission and slippage on every position change."},
                {"title": "Repeat with seeds", "text": "Report the spread across random seeds, not the best run."},
                {"title": "Split by regime", "text": "Check trending, ranging, high and low volatility separately."},
                {"title": "Forward-test on demo", "text": "Run for months and compare with the backtest."},
            ]},
            {"kind": "table", "heading": "Gates before any live money", "headers": ["Gate", "Passes when"], "rows": [
                ["1. Net of costs", "Walk-forward results stay positive after spread, commission and slippage"],
                ["2. Cost stress", "Results survive doubling the spread"],
                ["3. Stability", "Holds across seeds and at least three market regimes"],
                ["4. Multiple testing", "The number of variants tried is recorded and adjusted for"],
                ["5. Forward test", "At least three months of demo trading that tracks the backtest"],
                ["6. Limits", "Maximum drawdown, daily loss and a stop rule are written down in advance"],
                ["7. Pilot", "Only then, the smallest live size with every limit unchanged"],
            ]},
            {"kind": "callout", "tone": _INFO, "heading": "Use the warehouse as your lab", "text": "The signal mining page shows hit rates with intervals from your own forward test, which is exactly gate 5."},
        ],
    },
    "technology/quantum": {
        "title": "Quantum models",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "Two working quantum machine-learning models, run as exact simulations of the circuits on an ordinary computer.",
        "sections": [
            {"kind": "cards", "heading": "What is built", "items": [
                {"icon": "bi-cpu", "title": "Circuit simulator", "text": "A state-vector simulator in numpy: rotations, Hadamard and CNOT gates on 4 qubits, tested against known gate results."},
                {"icon": "bi-diagram-2", "title": "Variational quantum classifier", "text": "Features become qubit rotations, a trainable circuit follows, and one qubit is measured. Trained with the parameter-shift rule, whose gradients are checked against finite differences."},
                {"icon": "bi-grid-3x3", "title": "Quantum kernel SVM", "text": "Each bar becomes a quantum state. The overlap of two states is the kernel of a support-vector machine."},
                {"icon": "bi-clipboard-data", "title": "Same tests as every model", "text": "Both go through walk-forward evaluation and get the same honest verdicts. VVIP members can use them on their symbols."},
            ]},
            {"kind": "diagram", "heading": "The circuit", "template": "diagrams/qcircuit.html"},
            {"kind": "table", "heading": "Honest status", "headers": ["Question", "Answer"], "rows": [
                ["Does it run on quantum hardware?", "No. It simulates the circuits exactly on a normal computer. 4 qubits is trivial to simulate."],
                ["Does it find real patterns?", "Yes, when they exist. On data with a planted pattern both models detect it. See the Models page."],
                ["Does it beat classical models?", "No advantage has been shown. On random data every model, quantum or not, scores about 50%."],
                ["Why include it?", "So you can test the idea yourself under the same rules as everything else, instead of taking anyone's word for it."],
            ]},
            {"kind": "table", "heading": "What to read", "headers": ["Source", "Why it matters"], "rows": [
                ["arXiv 2601.03802", "A head-to-head comparison of quantum and classical machine learning. Read it for the exact conditions tested."],
                ["Literature review (PMC, 2026)", "A survey of quantum computing in finance, its applications and open challenges for trustworthy financial AI."],
            ]},
            {"kind": "callout", "tone": _WARN, "heading": "Our position", "text": "We know of no demonstrated practical advantage of quantum methods for trading. These models are offered for research. Treat any result, from any model, as a hypothesis to test."},
        ],
    },
    "technology/ai-assistant": {
        "title": "AI assistant",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "Where language models can help with research, and where they must not be trusted.",
        "sections": [
            {"kind": "cards", "heading": "Planned uses", "items": [
                {"icon": "bi-chat-square-text", "title": "Signal explainer", "text": "Plain-language notes on why a signal fired, from its features and probability."},
                {"icon": "bi-newspaper", "title": "Weekly research digest", "text": "A summary of your hit rates, drawdown and data gaps."},
                {"icon": "bi-bug", "title": "Anomaly notes", "text": "Flag odd data: gaps, spikes, a bridge that went quiet."},
                {"icon": "bi-question-circle", "title": "Ask your data", "text": "Questions about your own warehouse tables, answered with queries you can inspect."},
            ]},
            {"kind": "table", "heading": "Guardrails", "headers": ["Rule", "Reason"], "rows": [
                ["Never used to decide a trade", "Language models are not validated forecasters"],
                ["Answers cite the query or table", "So you can check them"],
                ["Only your own data", "Role scoping applies to every question"],
                ["Off by default", "Nothing is sent to an external model without your opt-in"],
            ]},
            {"kind": "callout", "tone": _INFO, "heading": "Status: planned", "text": "The assistant is not built yet. The statistical models and warehouse come first, because they are what the assistant would explain."},
        ],
    },
    "technology/bridge-api": {
        "title": "Bridge and API",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "A token-authenticated JSON API connects the agent on your machine to your account here.",
        "sections": [
            {"kind": "table", "heading": "Endpoints", "headers": ["Method", "Path", "Purpose"], "rows": [
                ["GET", "/api/v1/config", "Enabled symbols and the risk settings"],
                ["POST", "/api/v1/heartbeat", "Mark the agent online"],
                ["POST", "/api/v1/snapshot", "Balance, equity, open positions"],
                ["POST", "/api/v1/bars", "Up to 500 closed candles"],
                ["POST", "/api/v1/signals", "One model output"],
                ["POST", "/api/v1/trades", "An order (real orders need the owner to enable them)"],
                ["POST", "/api/v1/errors", "The agent reports a problem to administrators"],
            ]},
            {"kind": "code", "heading": "Example call", "code": "curl -X POST https://YOUR-SITE/api/v1/snapshot \\\n  -H \"Authorization: Bearer bsb_your_token\" \\\n  -H \"Content-Type: application/json\" \\\n  -d '{\"balance\": 10000, \"equity\": 10012.5, \"open_positions\": 0}'"},
            {"kind": "steps", "heading": "Run the agent", "items": [
                {"title": "Register the account", "text": "Broker accounts page: add the number and server, copy the token once."},
                {"title": "Install", "text": "In the bridge_agent folder: pip install -r requirements.txt."},
                {"title": "Configure", "text": "Copy .env.example to .env in the agent folder and fill in BRIDGE_URL, BRIDGE_TOKEN and your MT5 login."},
                {"title": "Test", "text": "python agent.py --once sends one full cycle."},
                {"title": "Run", "text": "python agent.py repeats every few minutes."},
            ]},
            {"kind": "callout", "tone": _INFO, "heading": "Paid plans", "text": "The API answers 402 when the account owner has no paid plan. The config call returns the models your plan allows, so a symbol set to a quantum model quietly uses logistic regression on a lower plan."},
            {"kind": "callout", "tone": _WARN, "heading": "Protect the token", "text": "Anyone with the token can post data as your account. Rotate it from the account page if it leaks. The old token stops working immediately."},
        ],
    },
    "technology/security": {
        "title": "Security",
        "eyebrow": "Technology",
        "group": "technology",
        "intro": "How the platform limits what can go wrong.",
        "sections": [
            {"kind": "cards", "heading": "Design choices", "items": [
                {"icon": "bi-key", "title": "No broker passwords", "text": "Accounts are registered by number. The password stays in your own MT5 terminal."},
                {"icon": "bi-hash", "title": "Hashed tokens", "text": "Connection tokens are shown once and stored only as a SHA-256 hash."},
                {"icon": "bi-lock", "title": "Real trading is opt-in", "text": "Real accounts work only after they are switched on in the agent and on the site."},
                {"icon": "bi-person-lock", "title": "Role checks everywhere", "text": "Every page checks the role server-side. A test walks every role through every page."},
                {"icon": "bi-eye-slash", "title": "Data scoping", "text": "Members see platform signals and their own data. Other members' accounts return not found."},
                {"icon": "bi-shield-check", "title": "Standard web protections", "text": "CSRF protection, secure cookies and HTTPS when deployed."},
                {"icon": "bi-credit-card-2-front", "title": "Safe payments", "text": "M-Pesa results are matched to a pending payment, checked against the amount, applied once, and the callback URL carries a private secret."},
                {"icon": "bi-google", "title": "Careful Google sign-in", "text": "Google tokens are verified for signature, expiry and audience. An existing password account is never linked by email alone."},
                {"icon": "bi-bug", "title": "Error tracking", "text": "Unhandled errors are recorded without request bodies or cookies, and administrators are told about new ones."},
            ]},
            {"kind": "table", "heading": "Threats and mitigations", "headers": ["Threat", "Mitigation"], "rows": [
                ["Leaked database", "Only token hashes and account numbers are stored, never passwords"],
                ["Stolen token", "Rotate on the account page. Tokens grant data upload, not trading"],
                ["Bad data upload", "Strict validation, size limits and finite-number checks on every field"],
                ["Privilege escalation", "Server-side role checks and tests. Admins cannot change their own role"],
                ["Bots on forms", "Honeypot field on the contact form"],
            ]},
            {"kind": "text", "heading": "Still on the hardening list", "bullets": [
                "Rate limiting on login and API calls",
                "Two-factor sign-in and password reset by email",
                "Automated backups and an audit trail for role changes",
            ]},
        ],
    },
    "telegram-bot": {
        "title": "Telegram bot",
        "eyebrow": "Product",
        "intro": "Signals and order notices where you already are.",
        "sections": [
            {"kind": "steps", "heading": "Set it up", "items": [
                {"title": "Create the bot", "text": "Message @BotFather, create a bot and copy the token into TELEGRAM_BOT_TOKEN."},
                {"title": "Register the webhook", "text": "Point Telegram at /telegram/webhook/ on your HTTPS site with a secret token."},
                {"title": "Get your chat ID", "text": "Send /start to the bot. It replies with your numeric chat ID."},
                {"title": "Link and allow", "text": "Save the ID in your profile, and ask an administrator to add it to the allow-list for /status."},
            ]},
            {"kind": "table", "heading": "Commands", "headers": ["Command", "What it does", "Who can use it"], "rows": [
                ["/start", "Shows your chat ID and the command list", "Anyone"],
                ["/status", "Latest model signal", "Allow-listed chats only"],
                ["Alerts", "Signal and demo-order notices", "The configured alert chat"],
            ]},
            {"kind": "callout", "tone": _INFO, "heading": "Beware of fake signal groups", "text": "Kenya's DCI has warned about fake profits in flashy forex and crypto schemes. This bot never asks for deposits, and nobody on the platform will ask you to send money."},
        ],
    },
    "access": {
        "title": "Access levels",
        "eyebrow": "Access",
        "intro": "What a guest sees, and what each member level unlocks.",
        "sections": [
            {"kind": "table", "heading": "Who sees what", "headers": ["Area", "Guest", "Starter (free)", "Regular", "VIP", "VVIP", "Admin"], "rows": [
                ["Public pages, Technology and risk calculator", "✓", "✓", "✓", "✓", "✓", "✓"],
                ["Dashboard, profile, Google sign-in", "—", "✓", "✓", "✓", "✓", "✓"],
                ["Broker accounts you can register", "—", "1", "2", "5", "10", "50"],
                ["Agent connection and Telegram alerts (paid)", "—", "—", "✓", "✓", "✓", "✓"],
                ["Downloads: your pre-filled agent", "—", "—", "✓", "✓", "✓", "✓"],
                ["Logistic and boosting models", "—", "—", "✓", "✓", "✓", "✓"],
                ["Full signal history, data warehouse, explorer", "—", "—", "✓", "✓", "✓", "✓"],
                ["Regime-filtered model, signal mining, trade log", "—", "—", "—", "✓", "✓", "✓"],
                ["Quantum models, research lab, CSV exports", "—", "—", "—", "—", "✓", "✓"],
                ["Error tracker and user management", "—", "—", "—", "—", "—", "✓"],
            ]},
            {"kind": "callout", "tone": _INFO, "heading": "Before you charge anyone", "text": "Paid levels come from plans bought with M-Pesa; an administrator can also grant a level. Selling signals, copy trading or managing other people's money can require a licence. For example, in Kenya the Capital Markets Authority licenses online forex brokers and money managers under the Capital Markets (Online Foreign Exchange Trading) Regulations, 2017, and has warned about unlicensed platforms. Take legal advice before charging for access."},
            {"kind": "cta", "text": "Plans are paid with M-Pesa", "label": "See pricing", "url": "billing:pricing"},
        ],
    },
    "about": {
        "title": "About",
        "eyebrow": "Company",
        "intro": "A research and demo-trading toolkit that keeps an honest record.",
        "sections": [
            {"kind": "text", "heading": "What it is", "paragraphs": [
                "BentelySniperBridge connects a transparent machine-learning signal model to MetaTrader 5, with risk limits, a data warehouse, role-based access and Telegram alerts. It helps you find out whether a signal has any edge out of sample, and it logs every decision, including the ones that did nothing.",
            ]},
            {"kind": "cards", "heading": "Principles", "items": [
                {"icon": "bi-lightbulb", "title": "Test before trust", "text": "Walk-forward validation, realistic costs and months of demo trading before any live money."},
                {"icon": "bi-eye", "title": "Honest reporting", "text": "Losses and flat periods are shown alongside wins."},
                {"icon": "bi-shield-lock", "title": "Safety by default", "text": "Demo by default, stop-losses on every order and hard daily limits."},
            ]},
            {"kind": "callout", "tone": _WARN, "heading": "What it is not", "text": "It is not an investment adviser, a managed-money service or a guaranteed-profit system."},
        ],
    },
    "faq": {
        "title": "Frequently asked questions",
        "eyebrow": "Company",
        "intro": "Straight answers, including the uncomfortable ones.",
        "sections": [
            {"kind": "faq", "items": [
                {"q": "Is it profitable?", "a": "Nobody can promise that. Backtests and demo results are simulated, and most retail CFD accounts lose money. The platform exists to measure whether a signal works, not to promise that it does."},
                {"q": "Is it accurate on all timeframes?", "a": "No system is. Every symbol and timeframe is scored separately, and short timeframes are dominated by costs. H1 and above is the sensible place to start testing."},
                {"q": "Can I start with $10?", "a": "Only on a broker that offers cent or micro accounts, and even then spread matters. On a standard account the minimum lot makes a 1% risk rule impossible at $10. Try the risk calculator."},
                {"q": "Does it work on every pair my broker offers?", "a": "It can score any symbol your MT5 terminal lists, after an administrator enables it. Quality will differ by symbol, so each one needs its own testing."},
                {"q": "Do I give you my broker password?", "a": "No. You register the account number only. The agent runs on your own machine, where the password stays."},
                {"q": "Is quantum computing used?", "a": "Yes, in simulation. Two quantum models run as exact circuit simulations on a normal computer, with no quantum hardware. They are tested like every other model, and we know of no demonstrated advantage for trading."},
                {"q": "How do I pay?", "a": "On the Pricing page choose a plan, enter your M-Pesa number, and approve the prompt on your phone with your PIN. Your plan switches on within seconds."},
                {"q": "Do I need to find my Telegram chat ID?", "a": "No. Press Connect Telegram in your profile and then Start in Telegram. The two accounts are linked automatically."},
                {"q": "Can it trade a live account?", "a": "Yes, once enabled with ALLOW_LIVE=1 in the agent and ALLOW_LIVE_TRADING=1 on the site. Test on demo first; real money can be lost."},
                {"q": "Do VIP and VVIP make the model better?", "a": "No. Levels only change which tools you can open. Model output is the same for everyone."},
                {"q": "How do I check my broker is licensed?", "a": "Use your national regulator's public register. In Kenya that is the Capital Markets Authority; in the UK the FCA."},
            ]},
            {"kind": "cta", "text": "Still have a question?", "label": "Contact us", "url": "core:contact"},
        ],
    },
    "risk": {
        "title": "Risk disclosure",
        "eyebrow": "Legal",
        "intro": "Please read this before you use any trading tool.",
        "sections": [
            {"kind": "callout", "tone": _WARN, "heading": "Most retail accounts lose money", "text": "Analysis by EU national regulators found that 74% to 89% of retail CFD accounts typically lose money, and EU rules make each provider publish its own figure. Leverage can make losses arrive quickly."},
            {"kind": "text", "heading": "Key risks", "bullets": [
                "Leveraged products such as forex and CFDs can lose money rapidly, and losses can exceed deposits depending on your broker.",
                "Backtests, demo accounts and model outputs are simulated. Live trading differs through spread, slippage, latency and rejected orders.",
                "Machine-learning models can overfit and stop working when markets change.",
                "Small accounts are especially exposed: the minimum lot size can force more risk per trade than intended.",
                "Nothing on this platform is financial, investment, legal or tax advice.",
                "Only trade money you can afford to lose, and only through a broker licensed by your national regulator.",
            ]},
        ],
    },
    "terms": {
        "title": "Terms and conditions",
        "eyebrow": "Legal",
        "intro": "Summary terms. Placeholder text for a lawyer to replace before launch.",
        "sections": [
            {"kind": "text", "heading": "Summary", "bullets": [
                "You must be of legal age in your jurisdiction to create an account.",
                "You are responsible for keeping your credentials, connection tokens and Telegram chat private.",
                "Accounts that misuse the service, or try to reach live accounts without authorisation, may be suspended.",
                "Access levels can be changed by an administrator at any time.",
                "Paid plans give access to software tools for the period paid for. Prices are shown on the Pricing page.",
                "No warranty is given that the software or any signal is accurate, profitable or fit for any purpose.",
            ]},
        ],
    },
    "privacy": {
        "title": "Privacy",
        "eyebrow": "Legal",
        "intro": "What the platform stores. Placeholder text for a lawyer to complete.",
        "sections": [
            {"kind": "text", "heading": "Data we hold", "bullets": [
                "Account data: username, email address, access level and the time you accepted the terms.",
                "Broker account numbers, server names and hashed connection tokens. Broker passwords are never stored.",
                "Market data, signals, demo trades and account snapshots your agent sends.",
                "Optional Telegram chat ID and username, used only to deliver alerts, and your Google account ID if you sign in with Google.",
                "Your M-Pesa phone number and payment records (amount, receipt number, time). We never see your M-Pesa PIN.",
                "Messages you send through the contact form, and your email if you join the research list.",
            ]},
        ],
    },
}

MEMBER_PAGES = {
    "setup-guide": {
        "title": "Setup guide",
        "eyebrow": "Members",
        "intro": "Connect your demo or real account and run your agent. The Downloads page does most of this for you.",
        "sections": [
            {"kind": "steps", "heading": "Steps", "items": [
                {"title": "Open a trading account", "text": "Install MetaTrader 5 and log in (start with a demo account). Keep the terminal running."},
                {"title": "Register it here", "text": "Broker accounts page: add the account number and server, then copy the token. It is shown once."},
                {"title": "Get the agent", "text": "Use the bridge_agent folder from the project and run pip install -r requirements.txt."},
                {"title": "Configure", "text": "Copy .env.example to .env in the agent folder and fill in BRIDGE_URL, BRIDGE_TOKEN, MT5_LOGIN, MT5_PASSWORD and MT5_SERVER. The file stays on your PC."},
                {"title": "Test one cycle", "text": "python agent.py --once. The account should show Online here."},
                {"title": "Let it run", "text": "python agent.py repeats every few minutes. Use Task Scheduler to start it at login."},
                {"title": "Watch the warehouse", "text": "Signals appear on your dashboard and get scored as each next bar closes."},
            ]},
            {"kind": "callout", "tone": _WARN, "heading": "Demo first", "text": "Order placement is off unless you set MT5_EXECUTION_ENABLED=1 on your own machine, and real accounts also need ALLOW_LIVE=1."},
        ],
    },
    "research-lab": {
        "title": "Research lab",
        "eyebrow": "Members",
        "intro": "How to decide whether a model has an edge, or just a good backtest.",
        "sections": [
            {"kind": "text", "heading": "Evaluation checklist", "bullets": [
                "Use walk-forward validation: train on the past, test on the next unseen window, then roll forward.",
                "Charge realistic spread, commission and slippage on every position change.",
                "Count how many variants you tried. The more you test, the likelier a lucky winner appears.",
                "Repeat with several random seeds and report the spread, not the best run.",
                "Check results by regime: trending, ranging, high and low volatility.",
                "Forward-test on demo for months before any live use, and set a stop rule in advance.",
            ]},
            {"kind": "cards", "heading": "Experiments to run", "items": [
                {"icon": "bi-1-circle", "title": "Baseline versus boosting", "text": "Compare the logistic baseline with LightGBM on the same walk-forward splits."},
                {"icon": "bi-2-circle", "title": "Timeframe sweep", "text": "Score M15, H1, H4 and D1 separately and compare net of costs."},
                {"icon": "bi-3-circle", "title": "Cost sensitivity", "text": "Double the spread and see whether any edge survives."},
                {"icon": "bi-4-circle", "title": "Regime filter ablation", "text": "Does standing aside in poor regimes help, or just reduce trades?"},
            ]},
            {"kind": "cta", "text": "Take the data with you", "label": "Export signals (CSV)", "url": "core:signals_csv"},
        ],
    },
}
