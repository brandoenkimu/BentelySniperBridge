import io
import numpy as np
import pandas as pd
from django.core.management import CommandError, call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from accounts.models import User

from . import quantum as q
from .entitlements import allowed_models, resolve_model
from .evaluation import synthetic_series, walk_forward
from .mlmodels import make_model
from .modelinfo import MODEL_INFO
from .models import ModelRun
from .strategy import predict_next


def rule(Z):
    return (Z[:, 0] + 0.5 * Z[:, 1] > 0).astype(int)


class SimulatorTests(SimpleTestCase):
    def test_gates_match_textbook_results(self):
        state = q.zero_state(2, 1)
        flipped = q.apply_1q(state, 2, 0, q.ry(np.array([np.pi])))  # RY(pi) turns |00> into |10>
        self.assertAlmostEqual(abs(flipped[0, 2]) ** 2, 1.0)
        entangled = q.cnot(flipped, 2, 0, 1)  # CNOT turns |10> into |11>
        self.assertAlmostEqual(abs(entangled[0, 3]) ** 2, 1.0)
        plus = q.apply_1q(state, 2, 0, q.HADAMARD)
        np.testing.assert_allclose(np.abs(plus[0]) ** 2, [0.5, 0, 0.5, 0], atol=1e-12)

    def test_states_stay_normalised_and_z_expectation_is_sensible(self):
        angles = np.random.default_rng(1).uniform(-3, 3, (50, 4))
        state = q.zero_state(4, 50)
        for k in range(4):
            state = q.apply_1q(state, 4, k, q.ry(angles[:, k]))
            state = q.apply_1q(state, 4, k, q.rz(angles[:, k]))
        state = q.cnot(state, 4, 0, 1)
        np.testing.assert_allclose(np.linalg.norm(state, axis=1), 1.0, atol=1e-12)
        np.testing.assert_allclose(q.expect_z(state, 4, 0), np.cos(angles[:, 0]), atol=1e-12)  # RY then RZ leaves Z(q0) = cos(angle)

    def test_per_sample_and_shared_gates_agree(self):
        state = q.zero_state(3, 4)
        shared = q.apply_1q(state, 3, 1, q.ry(0.7))
        per_sample = q.apply_1q(state, 3, 1, q.ry(np.full(4, 0.7)))
        np.testing.assert_allclose(shared, per_sample, atol=1e-12)


class QuantumLearningTests(SimpleTestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        rng = np.random.default_rng(0)
        cls.X, cls.Xt = rng.normal(size=(300, 4)), rng.normal(size=(400, 4))

    def test_parameter_shift_gradient_matches_finite_differences(self):
        model = q.VariationalQuantumClassifier(seed=1)
        y = rule(self.X).astype(float)
        model.mean, model.std = self.X.mean(0), self.X.std(0) + 1e-9
        encoded = model._encode(q._angles(self.X, model.mean, model.std))
        params = np.random.default_rng(1).normal(0, 0.3, (2, 4, 2))

        def loss(p):
            pr = np.clip((1 + model._run(encoded, p)) / 2, 1e-6, 1 - 1e-6)
            return -np.mean(y * np.log(pr) + (1 - y) * np.log(1 - pr))

        pr = np.clip((1 + model._run(encoded, params)) / 2, 1e-6, 1 - 1e-6)
        dloss_dz = ((pr - y) / (pr * (1 - pr))) * 0.5 / len(y)
        for idx in [(0, 1, 0), (1, 3, 1), (0, 0, 1)]:
            up, down = params.copy(), params.copy()
            up[idx] += np.pi / 2
            down[idx] -= np.pi / 2
            shift = np.sum(dloss_dz * (model._run(encoded, up) - model._run(encoded, down)) / 2)
            a, b = params.copy(), params.copy()
            a[idx] += 1e-5
            b[idx] -= 1e-5
            self.assertAlmostEqual(shift, (loss(a) - loss(b)) / 2e-5, places=6)

    def test_variational_circuit_learns_a_pattern(self):
        model = q.VariationalQuantumClassifier(seed=0).fit(self.X, rule(self.X))
        self.assertGreater(((model.proba_up(self.Xt) > 0.5) == rule(self.Xt)).mean(), 0.80)

    def test_quantum_kernel_is_a_valid_kernel_and_learns(self):
        model = q.QuantumKernelClassifier().fit(self.X, rule(self.X))
        K = model.kernel(model.train_states, model.train_states)
        np.testing.assert_allclose(np.diag(K), 1.0, atol=1e-10)
        np.testing.assert_allclose(K, K.T, atol=1e-10)
        self.assertGreater(np.linalg.eigvalsh(K).min(), -1e-8)  # positive semi-definite
        self.assertGreaterEqual(K.min(), -1e-12)
        self.assertGreater(((model.proba_up(self.Xt) > 0.5) == rule(self.Xt)).mean(), 0.85)


class RegistryTests(SimpleTestCase):
    def test_every_catalogue_model_has_a_working_implementation(self):
        rng = np.random.default_rng(3)
        X = rng.normal(size=(120, 4))
        X[:, 2] = np.abs(X[:, 2]) + 0.1  # volatility is positive
        y = rule(X)
        for name in MODEL_INFO:
            p = make_model(name).fit(X, y).proba_up(X[:10])
            self.assertEqual(p.shape, (10,), name)
            self.assertTrue(((p >= 0) & (p <= 1)).all(), name)
        with self.assertRaises(ValueError):
            make_model("nonsense")

    def test_regime_ensemble_steps_aside_in_wild_markets(self):
        rng = np.random.default_rng(4)
        X = np.abs(rng.normal(size=(200, 4))) + 0.1
        model = make_model("regime").fit(X, (X[:, 0] > 1).astype(int))
        wild = X[:3].copy()
        wild[:, 2] = X[:, 2].max() * 100
        np.testing.assert_allclose(model.proba_up(wild), 0.5)

    def test_predict_next_runs_with_every_model(self):
        rng = np.random.default_rng(5)
        df = pd.DataFrame({"close": 1.1 + np.cumsum(rng.normal(0, 0.001, 260))})
        for name in MODEL_INFO:
            prediction = predict_next(df, model=name, train_bars=200)
            self.assertIn(prediction.direction, {"buy", "sell", "hold"}, name)
            self.assertTrue(0 <= prediction.probability_up <= 1, name)
        with self.assertRaises(ValueError):
            predict_next(df, model="nonsense")


class EvaluationTests(SimpleTestCase):
    def test_a_planted_pattern_is_found(self):
        result = walk_forward(synthetic_series("planted", n=1400), model="logistic", train_bars=400, step=200)
        self.assertGreater(result["hit_rate"], 0.55)
        self.assertGreater(result["lo"], 0.5)
        self.assertEqual(result["verdict"], "Above chance, before costs")

    def test_random_data_scores_about_fifty_percent_so_the_test_is_not_biased(self):
        rates = [walk_forward(synthetic_series("random", n=800, seed=100 + s), model="logistic", train_bars=300, step=200)["hit_rate"] for s in range(8)]
        self.assertAlmostEqual(float(np.mean(rates)), 0.5, delta=0.04)

    def test_quantum_models_run_through_the_same_evaluation(self):
        for name in ("qkernel", "qvc"):
            result = walk_forward(synthetic_series("planted", n=700), model=name, train_bars=250, step=200)
            self.assertIn(result["verdict"], {"Too few signals", "No edge detected", "Above chance, before costs", "Below chance"})
            self.assertGreater(result["test_rows"], 100)

    def test_too_little_data_is_a_clear_error(self):
        with self.assertRaises(ValueError):
            walk_forward(synthetic_series("random", n=100), train_bars=500)


class EntitlementTests(TestCase):
    def test_models_follow_the_plan(self):
        names = {r: set(allowed_models(User(username=r, role=r))) for r in ("starter", "regular", "vip", "vvip")}
        self.assertEqual(names["starter"], set())
        self.assertEqual(names["regular"], {"logistic", "gbm"})
        self.assertEqual(names["vip"], {"logistic", "gbm", "regime"})
        self.assertEqual(names["vvip"], set(MODEL_INFO))
        self.assertEqual(resolve_model(User(username="r", role="regular"), "qvc"), "logistic")
        self.assertEqual(resolve_model(User(username="v", role="vvip"), "qvc"), "qvc")


class TrainCommandAndPageTests(TestCase):
    def test_train_command_records_runs_and_can_publish(self):
        out = io.StringIO()
        call_command("train_models", "--synthetic", "--models", "logistic,gbm", "--train-bars", "300", "--step", "200", "--publish", stdout=out)
        self.assertEqual(ModelRun.objects.count(), 4)
        self.assertTrue(ModelRun.objects.filter(published=True).count() == 4)
        planted = ModelRun.objects.get(symbol="SYNTH-PLANTED", model="logistic")
        self.assertGreater(planted.hit_rate, 0.5)
        self.assertIn("SYNTH-PLANTED", out.getvalue())

    def test_unknown_model_and_missing_data_are_clear_errors(self):
        with self.assertRaises(CommandError):
            call_command("train_models", "--synthetic", "--models", "magic")
        with self.assertRaises(CommandError):
            call_command("train_models")  # no bars in the database

    def test_models_page_hides_unpublished_runs_from_members_and_admins_can_publish(self):
        ModelRun.objects.create(model="logistic", symbol="PUBLIC1", timeframe="H1", published=True, verdict="No edge detected")
        ModelRun.objects.create(model="gbm", symbol="HIDDEN1", timeframe="H1", published=False, verdict="No edge detected")
        member = User.objects.create_user("m", password="Str0ng-pass-123", role="regular")
        self.client.force_login(member)
        page = self.client.get(reverse("core:models")).content.decode()
        self.assertIn("PUBLIC1", page)
        self.assertNotIn("HIDDEN1", page)
        self.assertIn("Quantum (simulated)", page)
        self.assertIn("VVIP plan", page)  # quantum models show as locked
        run = ModelRun.objects.get(symbol="HIDDEN1")
        self.assertEqual(self.client.post(reverse("core:model_run_publish", args=[run.pk])).status_code, 403)
        admin = User.objects.create_user("a", password="Str0ng-pass-123", role="admin")
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse("core:models")), "HIDDEN1")
        self.client.post(reverse("core:model_run_publish", args=[run.pk]))
        run.refresh_from_db()
        self.assertTrue(run.published)
