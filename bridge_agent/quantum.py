"""A small state-vector quantum circuit simulator (numpy only) and two quantum machine-learning classifiers.

Everything here is a classical simulation of quantum circuits on an ordinary computer.
No quantum hardware is involved, and nothing here is claimed to beat classical models.
"""
import numpy as np


def zero_state(n, batch):
    state = np.zeros((batch, 2 ** n), dtype=complex)
    state[:, 0] = 1.0
    return state


def apply_1q(state, n, qubit, gate):
    """Apply a 2x2 gate (or one gate per sample, shape (batch, 2, 2)). Qubit 0 is the most significant bit."""
    batch = state.shape[0]
    view = state.reshape(batch, 2 ** qubit, 2, 2 ** (n - qubit - 1))
    out = np.einsum("ij,najb->naib", gate, view) if gate.ndim == 2 else np.einsum("nij,najb->naib", gate, view)
    return out.reshape(batch, 2 ** n)


def ry(theta):
    theta = np.asarray(theta, dtype=float)
    c, s = np.cos(theta / 2), np.sin(theta / 2)
    gate = np.zeros(theta.shape + (2, 2), dtype=complex)
    gate[..., 0, 0], gate[..., 0, 1], gate[..., 1, 0], gate[..., 1, 1] = c, -s, s, c
    return gate


def rz(theta):
    theta = np.asarray(theta, dtype=float)
    phase = np.exp(-0.5j * theta)
    gate = np.zeros(theta.shape + (2, 2), dtype=complex)
    gate[..., 0, 0], gate[..., 1, 1] = phase, np.conj(phase)
    return gate


HADAMARD = np.array([[1, 1], [1, -1]], dtype=complex) / np.sqrt(2)


def cnot(state, n, control, target):
    index = np.arange(2 ** n)
    flip = 1 << (n - 1 - target)
    perm = np.where((index >> (n - 1 - control)) & 1, index ^ flip, index)
    return state[:, perm]


def expect_z(state, n, qubit):
    """Expectation of Pauli-Z on one qubit, in [-1, 1], for every sample."""
    bits = (np.arange(2 ** n) >> (n - 1 - qubit)) & 1
    return (np.abs(state) ** 2) @ (1 - 2 * bits)


def _angles(X, mean, std):
    # arctan keeps the angle odd and monotone in the feature (sign preserved), range (-pi/2, pi/2)
    return np.arctan((np.asarray(X, dtype=float) - mean) / std)


class VariationalQuantumClassifier:
    """Angle-encode the features on `n_qubits`, apply trainable rotations and entanglers, read out Z on qubit 0.
    Trained with the parameter-shift rule and Adam."""

    name = "qvc"

    def __init__(self, n_qubits=4, layers=2, epochs=60, lr=0.15, seed=0):
        self.n, self.layers, self.epochs, self.lr, self.seed = n_qubits, layers, epochs, lr, seed
        self.params = None

    def _encode(self, angles):
        state = zero_state(self.n, angles.shape[0])
        for q in range(self.n):
            state = apply_1q(state, self.n, q, ry(angles[:, q]))
            state = apply_1q(state, self.n, q, rz(angles[:, q]))
        return state

    def _run(self, encoded, params):
        state = encoded
        for layer in range(self.layers):
            for q in range(self.n):
                state = apply_1q(state, self.n, q, ry(params[layer, q, 0]))
                state = apply_1q(state, self.n, q, rz(params[layer, q, 1]))
            for q in range(self.n):
                state = cnot(state, self.n, q, (q + 1) % self.n)
        return expect_z(state, self.n, 0)

    def fit(self, X, y):
        X, y = np.asarray(X, dtype=float)[:, : self.n], np.asarray(y, dtype=float)
        self.mean, self.std = X.mean(axis=0), X.std(axis=0) + 1e-9
        encoded = self._encode(_angles(X, self.mean, self.std))
        params = np.random.default_rng(self.seed).normal(0, 0.3, (self.layers, self.n, 2))
        m, v = np.zeros_like(params), np.zeros_like(params)
        for step in range(1, self.epochs + 1):
            p = np.clip((1 + self._run(encoded, params)) / 2, 1e-6, 1 - 1e-6)
            dloss_dz = ((p - y) / (p * (1 - p))) * 0.5 / len(y)
            grad = np.zeros_like(params)
            for idx in np.ndindex(params.shape):  # parameter-shift rule: exact gradients from two shifted runs
                up, down = params.copy(), params.copy()
                up[idx] += np.pi / 2
                down[idx] -= np.pi / 2
                grad[idx] = np.sum(dloss_dz * (self._run(encoded, up) - self._run(encoded, down)) / 2)
            m = 0.9 * m + 0.1 * grad
            v = 0.999 * v + 0.001 * grad ** 2
            params = params - self.lr * (m / (1 - 0.9 ** step)) / (np.sqrt(v / (1 - 0.999 ** step)) + 1e-8)
        self.params = params
        return self

    def proba_up(self, X):
        X = np.asarray(X, dtype=float)[:, : self.n]
        return (1 + self._run(self._encode(_angles(X, self.mean, self.std)), self.params)) / 2


class QuantumKernelClassifier:
    """A support-vector machine whose kernel is the squared overlap of two quantum feature states."""

    name = "qkernel"

    def __init__(self, n_qubits=4, reps=1, C=1.0, seed=0):
        self.n, self.reps, self.C, self.seed = n_qubits, reps, C, seed

    def _states(self, X):
        angles = _angles(np.asarray(X, dtype=float)[:, : self.n], self.mean, self.std)
        state = zero_state(self.n, angles.shape[0])
        for _ in range(self.reps):
            for q in range(self.n):
                state = apply_1q(state, self.n, q, HADAMARD)
                state = apply_1q(state, self.n, q, rz(angles[:, q]))
            for q in range(self.n - 1):
                state = cnot(state, self.n, q, q + 1)
                state = apply_1q(state, self.n, q + 1, rz(angles[:, q] * angles[:, q + 1]))
                state = cnot(state, self.n, q, q + 1)
        return state

    def kernel(self, a_states, b_states):
        return np.abs(a_states @ b_states.conj().T) ** 2

    def fit(self, X, y):
        from sklearn.svm import SVC

        X = np.asarray(X, dtype=float)[:, : self.n]
        self.mean, self.std = X.mean(axis=0), X.std(axis=0) + 1e-9
        self.train_states = self._states(X)
        self.svc = SVC(kernel="precomputed", C=self.C).fit(self.kernel(self.train_states, self.train_states), np.asarray(y))
        return self

    def proba_up(self, X):
        decision = self.svc.decision_function(self.kernel(self._states(X), self.train_states))
        return 1 / (1 + np.exp(-2 * decision))
