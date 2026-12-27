"""Which models exist and which plan unlocks them. Pure data: safe to import anywhere."""

MODEL_INFO = {
    "logistic": {"label": "Logistic regression", "family": "Classical", "min_role": "regular", "max_train": 2000,
                 "blurb": "A fast, readable baseline on return, momentum and volatility features."},
    "gbm": {"label": "Gradient boosting", "family": "Classical", "min_role": "regular", "max_train": 2000,
            "blurb": "Shallow boosted trees. A strong, cheap benchmark for tabular data."},
    "regime": {"label": "Regime-filtered ensemble", "family": "Classical", "min_role": "vip", "max_train": 2000,
               "blurb": "Averages logistic and boosting, and stands aside in unusually volatile markets."},
    "qvc": {"label": "Variational quantum classifier", "family": "Quantum (simulated)", "min_role": "vvip", "max_train": 300,
            "blurb": "A 4-qubit parameterised circuit trained with the parameter-shift rule."},
    "qkernel": {"label": "Quantum kernel SVM", "family": "Quantum (simulated)", "min_role": "vvip", "max_train": 300,
                "blurb": "A support-vector machine whose kernel is the overlap of two quantum states."},
}
