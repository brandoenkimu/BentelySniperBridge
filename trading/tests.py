import numpy as np
import pandas as pd
from django.test import SimpleTestCase

from .risk import daily_loss_breached, position_size
from .strategy import Prediction, build_features, predict_next


class RiskTests(SimpleTestCase):
    def test_position_size_scales_with_equity(self):
        small = position_size(equity=1000, risk_pct=0.01, loss_per_lot=100)
        large = position_size(equity=2000, risk_pct=0.01, loss_per_lot=100)
        self.assertAlmostEqual(small, 0.10)
        self.assertAlmostEqual(large, 0.20)

    def test_position_size_skips_when_below_minimum(self):
        # $10 account, 0.5% risk, wide stop: volume rounds below the 0.01 minimum.
        self.assertEqual(position_size(equity=10, risk_pct=0.005, loss_per_lot=500), 0.0)

    def test_position_size_respects_maximum(self):
        self.assertEqual(
            position_size(equity=1e9, risk_pct=0.01, loss_per_lot=1, volume_max=5.0), 5.0
        )

    def test_daily_loss_limit(self):
        self.assertFalse(daily_loss_breached(10000, 9900, 0.02))
        self.assertTrue(daily_loss_breached(10000, 9800, 0.02))

    def test_daily_loss_blocks_bad_baseline(self):
        self.assertTrue(daily_loss_breached(0, 100, 0.02))


class StrategyTests(SimpleTestCase):
    def _random_walk(self, n=400, seed=7):
        rng = np.random.default_rng(seed)
        close = 1.10 + np.cumsum(rng.normal(0, 0.001, n))
        return pd.DataFrame({"close": close})

    def test_features_do_not_use_future_prices(self):
        df = self._random_walk()
        base = build_features(df["close"]).iloc[:200]
        changed = df.copy()
        changed.loc[changed.index[200:], "close"] *= 5  # alter only future bars
        after = build_features(changed["close"]).iloc[:200]
        pd.testing.assert_frame_equal(base, after)

    def test_predict_next_returns_valid_output(self):
        prediction = predict_next(self._random_walk(), train_bars=300, threshold=0.60)
        self.assertIsInstance(prediction, Prediction)
        self.assertIn(prediction.direction, {"buy", "sell", "hold"})
        self.assertGreaterEqual(prediction.probability_up, 0.0)
        self.assertLessEqual(prediction.probability_up, 1.0)

    def test_predict_next_rejects_short_history(self):
        with self.assertRaises(ValueError):
            predict_next(self._random_walk(n=30))
