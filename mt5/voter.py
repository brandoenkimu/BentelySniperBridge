"""All your models vote on each external high/low setup the EA finds. Run on the PC with MT5:

    python mt5/voter.py XAUUSD

Learns from bsb_setups_<symbol>.csv (written by the EA in Strategy Tester). The vote can block trades
only if it beat "take every setup" on newer setups it had not seen; otherwise it is advice only.
"""
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bridge_agent"))
from mlmodels import make_model  # noqa: E402

MODELS = ("logistic", "gbm", "qvc", "qkernel")
MINIMUM = 150


def fit(x, r):
    y = (r > 0).astype(int)
    if len(set(y)) < 2:
        raise ValueError("Setups are all winners or all losers: nothing to learn.")
    models = {name: make_model(name).fit(x[-1500:], y[-1500:]) for name in MODELS}
    return models, y.mean()


def vote(models, base, x):
    """(yes votes per row, average win probability per row). Yes = better than the usual win rate."""
    p = np.array([m.proba_up(x) for m in models.values()])
    return (p >= base).sum(axis=0), p.mean(axis=0)


def train(path):
    data = pd.read_csv(path, header=None).drop_duplicates(0).sort_values(0)
    if len(data) < MINIMUM:
        print(f"Only {len(data)} setups ({MINIMUM} needed): no vote yet.")
        return None
    x, r = data.iloc[:, 1:7].to_numpy(float), data.iloc[:, 7].to_numpy(float)
    cut = int(len(data) * 0.7)
    models, base = fit(x[:cut], r[:cut])
    yes, _ = vote(models, base, x[cut:])
    kept, every = r[cut:][yes >= 3], r[cut:]
    proven = len(kept) >= 30 and kept.sum() > max(every.sum(), 0)
    print(f"Unseen setups: all {len(every)} = {every.sum():+.1f}R. Vote keeps {len(kept)} = {kept.sum():+.1f}R.")
    print("The vote may block trades." if proven else "Not proven: the vote is shown but blocks nothing.")
    models, base = fit(x, r)
    return models, base, proven


def main():
    symbol = sys.argv[1] if len(sys.argv) > 1 else "XAUUSD"
    folder = Path(os.environ["APPDATA"]) / "MetaQuotes/Terminal/Common/Files"
    path = folder / f"bsb_setups_{symbol}.csv"
    ask, answer = folder / f"bsb_ask_{symbol}.csv", folder / f"bsb_vote_{symbol}.txt"
    trained = train(path) if path.exists() else print(f"No {path.name}: run Strategy Tester first.")
    if not trained:
        return
    models, base, proven = trained
    print("Waiting for live setups. Leave this window open.")
    while True:
        time.sleep(0.3)
        try:
            parts = ask.read_text(encoding="ascii").strip().split(",")
            ask.unlink()
            key, features = parts[0], np.array([[float(v) for v in parts[1:7]]])
            yes, p = vote(models, base, features)
            allow = int(yes[0] >= 3 or not proven)
            answer.write_text(f"{key},{allow},{yes[0]},{len(models)},{p[0]:.3f}", encoding="ascii")
            print(f"Setup {key}: {yes[0]}/{len(models)} yes, win probability {p[0]:.2f}")
        except FileNotFoundError:
            continue
        except (ValueError, OSError) as exc:
            print(f"Ignored a bad request: {exc}")


if __name__ == "__main__":
    main()
