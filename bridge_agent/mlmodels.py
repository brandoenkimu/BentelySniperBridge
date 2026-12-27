"""Every model behind one interface: fit(X, y) then proba_up(X) -> probability that the next bar closes up."""
import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

try:  # imported as a package (website, tests) or beside the agent script
    from .modelinfo import MODEL_INFO
    from .quantum import QuantumKernelClassifier, VariationalQuantumClassifier
except ImportError:
    from modelinfo import MODEL_INFO
    from quantum import QuantumKernelClassifier, VariationalQuantumClassifier


class _Scaled:
    def __init__(self, estimator):
        self.estimator, self.scaler = estimator, StandardScaler()

    def fit(self, X, y):
        self.estimator.fit(self.scaler.fit_transform(X), y)
        return self

    def proba_up(self, X):
        return self.estimator.predict_proba(self.scaler.transform(X))[:, 1]


def _logistic(seed):
    return _Scaled(LogisticRegression(max_iter=1000))


def _gbm(seed):
    return _Scaled(HistGradientBoostingClassifier(max_depth=3, learning_rate=0.05, max_iter=80, min_samples_leaf=20, random_state=seed))


class RegimeEnsemble:
    """Average of logistic and boosting. In unusually volatile markets it answers 0.5, meaning "no view"."""

    def __init__(self, seed=0, vol_index=2, factor=2.5):
        self.parts, self.vol_index, self.factor = [_logistic(seed), _gbm(seed)], vol_index, factor

    def fit(self, X, y):
        X = np.asarray(X, dtype=float)
        self.vol_median = float(np.median(X[:, self.vol_index]))
        for part in self.parts:
            part.fit(X, y)
        return self

    def proba_up(self, X):
        X = np.asarray(X, dtype=float)
        p = np.mean([part.proba_up(X) for part in self.parts], axis=0)
        return np.where(X[:, self.vol_index] > self.factor * self.vol_median, 0.5, p)


REGISTRY = {
    "logistic": _logistic,
    "gbm": _gbm,
    "regime": lambda seed: RegimeEnsemble(seed),
    "qvc": lambda seed: VariationalQuantumClassifier(seed=seed),
    "qkernel": lambda seed: QuantumKernelClassifier(seed=seed),
}


def make_model(name, seed=0):
    if name not in REGISTRY:
        raise ValueError(f"Unknown model: {name}")
    return REGISTRY[name](seed)
