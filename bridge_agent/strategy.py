"""Signal generation. Pick any model from `modelinfo.MODEL_INFO`.

Leakage rules followed here:
  * Features at bar t use only closes up to and including bar t.
  * The label for bar t is the sign of the return from t to t+1.
  * Training uses only labelled rows that exist before the latest bar.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

try:  # imported as a package (website, tests) or beside the agent script
    from .mlmodels import make_model
    from .modelinfo import MODEL_INFO
except ImportError:
    from mlmodels import make_model
    from modelinfo import MODEL_INFO

FEATURE_COLUMNS = ["ret1", "ret5", "vol20", "mom20"]


@dataclass
class Prediction:
    direction: str        # "buy", "sell" or "hold"
    probability_up: float


def build_features(close: pd.Series) -> pd.DataFrame:
    log_ret = np.log(close).diff()
    return pd.DataFrame(
        {
            "ret1": log_ret,
            "ret5": log_ret.rolling(5).sum(),
            "vol20": log_ret.rolling(20).std(),
            "mom20": close / close.shift(20) - 1,
        },
        index=close.index,
    )


def predict_next(df: pd.DataFrame, train_bars: int = 2000, threshold: float = 0.60, model: str = "logistic", seed: int = 0) -> Prediction:
    """Fit on past labelled bars and score the most recent bar.

    Returns "hold" unless the model's probability clears `threshold` in either direction.
    """
    if len(df) < 60:
        raise ValueError("Need at least 60 bars of history.")
    if model not in MODEL_INFO:
        raise ValueError(f"Unknown model: {model}")

    close = df["close"].astype(float)
    features = build_features(close)
    next_return = np.log(close).diff().shift(-1)
    labels = (next_return > 0).astype(int).rename("y")

    labelled = pd.concat([features, labels], axis=1).dropna().tail(min(train_bars, MODEL_INFO[model]["max_train"]))
    latest = features.iloc[[-1]].dropna()
    if latest.empty or labelled["y"].nunique() < 2:
        return Prediction(direction="hold", probability_up=0.5)

    fitted = make_model(model, seed).fit(labelled[FEATURE_COLUMNS].values, labelled["y"].values)
    p_up = float(fitted.proba_up(latest[FEATURE_COLUMNS].values)[0])

    if p_up >= threshold:
        direction = "buy"
    elif p_up <= 1 - threshold:
        direction = "sell"
    else:
        direction = "hold"
    return Prediction(direction=direction, probability_up=p_up)
