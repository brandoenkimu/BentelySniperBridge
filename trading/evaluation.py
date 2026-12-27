"""Walk-forward evaluation: train on the past, test on the next unseen window, roll forward."""
import numpy as np
import pandas as pd

from .mlmodels import make_model
from .stats import verdict, wilson
from .strategy import FEATURE_COLUMNS, build_features


def synthetic_series(kind="random", n=1500, seed=7):
    """Price series for demonstrations and tests. "planted" has real next-bar predictability, "random" has none."""
    rng = np.random.default_rng(seed)
    phi = 0.35 if kind == "planted" else 0.0
    returns = np.zeros(n)
    for t in range(1, n):
        returns[t] = phi * returns[t - 1] + rng.normal(0, 1)
    return pd.DataFrame({"close": 100 * np.exp(np.cumsum(returns) * 0.002)})


def walk_forward(df, model="logistic", train_bars=500, step=100, threshold=0.55, seed=0):
    close = df["close"].astype(float)
    data = pd.concat([build_features(close), np.log(close).diff().shift(-1).rename("fwd")], axis=1).dropna()
    if len(data) < train_bars + step:
        raise ValueError(f"Need at least {train_bars + step} usable bars, have {len(data)}.")
    parts = []
    for start in range(train_bars, len(data) - 1, step):
        train, test = data.iloc[start - train_bars:start], data.iloc[start:start + step]
        y = (train["fwd"] > 0).astype(int).values
        if len(set(y)) < 2:
            continue
        fitted = make_model(model, seed).fit(train[FEATURE_COLUMNS].values, y)
        parts.append(pd.DataFrame({"p": fitted.proba_up(test[FEATURE_COLUMNS].values), "fwd": test["fwd"].values}))
    res = pd.concat(parts, ignore_index=True)
    buys, sells = res[res.p >= threshold], res[res.p <= 1 - threshold]
    n_signals = len(buys) + len(sells)
    hits = int((buys.fwd > 0).sum() + (sells.fwd < 0).sum())
    lo, hi = wilson(hits, n_signals)
    return {
        "bars": len(data), "test_rows": len(res), "signals": n_signals, "hits": hits,
        "hit_rate": hits / n_signals if n_signals else None, "lo": lo, "hi": hi,
        "accuracy_all": float(((res.p > 0.5) == (res.fwd > 0)).mean()), "verdict": verdict(n_signals, lo, hi),
    }
