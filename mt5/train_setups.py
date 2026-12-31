"""Delete older bsb_setups_*.csv files after updating the EA: the columns changed.

Teach the EA which of YOUR setups tended to pay. Run on the PC with MT5:  python mt5/train_setups.py XAUUSD

First run Strategy Tester with InpUseModel=false over a long period: the EA writes the setup file.
The model is saved only if it improves results on newer trades it never saw.
"""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

symbol = sys.argv[1] if len(sys.argv) > 1 else "XAUUSD"
folder = Path(os.environ["APPDATA"]) / "MetaQuotes/Terminal/Common/Files"
data = pd.read_csv(folder / f"bsb_setups_{symbol}.csv", header=None).drop_duplicates(0).sort_values(0)
model_file = folder / f"bsb_model_{symbol}.txt"
if len(data) < 150:
    sys.exit(f"Only {len(data)} setups. At least 150 are needed: test a longer period.")
cut = int(len(data) * 0.7)
x, r = data.iloc[:, 1:7].to_numpy(float), data.iloc[:, 7].to_numpy(float)
mean, std = x[:cut].mean(0), x[:cut].std(0) + 1e-9
model = LogisticRegression(C=0.3).fit((x[:cut] - mean) / std, r[:cut] > 0)
score = model.predict_proba((x - mean) / std)[:, 1]
threshold = max(np.quantile(score[:cut], [0, 0.2, 0.4, 0.6]), key=lambda t: r[:cut][score[:cut] >= t].sum())
kept, every = r[cut:][score[cut:] >= threshold], r[cut:]
print(f"Unseen data: all setups {len(every)}, {every.sum():+.1f}R. Model keeps {len(kept)}, {kept.sum():+.1f}R.")
if len(kept) >= 30 and kept.sum() > max(every.sum(), 0):
    weights = model.coef_[0] / std
    bias = model.intercept_[0] - (weights * mean).sum()
    model_file.write_text(",".join(f"{v:.8f}" for v in [threshold, bias, *weights]), encoding="ascii")
    print("Saved. The EA will use it (InpUseModel=true).")
else:
    model_file.unlink(missing_ok=True)
    print("No proven improvement, so no model was saved.")
