"""The pool of 100 decision trees (specification Section 1.6, decision PO-D36).

Each tree is trained on a bootstrap sample of the development part, with
max_features='sqrt' and min_samples_leaf=20, and calibrated exactly like the
heterogeneous pool of opera-audit-ml (Platt, three predefined folds of the
development part, ensemble=False, preprocessing inside the pipeline).

The bootstrap is a step of the estimator itself (BootstrapTree): every call to
fit draws its own sample, with replacement and of the size of the data it
receives, from the tree's seed. The calibrator refits a clone of the estimator
in each fold and once more on the whole development part, so the bootstrap is
in force in every fit and the pool produced is the pool described. The draw
depends only on (seed, size of the data received), so it is reproducible; the
indices of the final fit are recorded.

Nested pools: the first 20, 50 and 100 trees in training order.
"""

from __future__ import annotations

import numpy as np

N_TREES = 100
NESTED = (20, 50, 100)
MAX_FEATURES = "sqrt"
MIN_SAMPLES_LEAF = 20


def tree_seeds(seed: int, n: int = N_TREES) -> list[int]:
    """One seed per tree: np.random.SeedSequence(seed).generate_state(n)."""
    return [int(s) for s in np.random.SeedSequence(seed).generate_state(n)]


def _bootstrap_tree_class():
    from sklearn.base import BaseEstimator, ClassifierMixin
    from sklearn.tree import DecisionTreeClassifier

    class BootstrapTree(ClassifierMixin, BaseEstimator):
        """A decision tree fitted on a bootstrap sample of whatever it receives."""

        def __init__(self, random_state: int = 0, max_features="sqrt", min_samples_leaf: int = 20):
            self.random_state = random_state
            self.max_features = max_features
            self.min_samples_leaf = min_samples_leaf

        def fit(self, X, y):
            y = np.asarray(y)
            self.classes_ = np.unique(y)
            rng = np.random.default_rng(self.random_state)
            idx = rng.integers(0, y.shape[0], size=y.shape[0])
            self.bootstrap_indices_ = idx
            self.tree_ = DecisionTreeClassifier(max_features=self.max_features,
                                                min_samples_leaf=self.min_samples_leaf,
                                                random_state=self.random_state)
            self.tree_.fit(X[idx], y[idx])
            return self

        def predict_proba(self, X):
            # A bootstrap sample can miss a class; the output always has one
            # column per class seen by fit, in the order of classes_.
            p = self.tree_.predict_proba(X)
            out = np.zeros((p.shape[0], self.classes_.size))
            for k, c in enumerate(self.tree_.classes_):
                out[:, int(np.searchsorted(self.classes_, c))] = p[:, k]
            return out

        def predict(self, X):
            return self.classes_[np.argmax(self.predict_proba(X), axis=1)]

    return BootstrapTree


def tree_configs(seed: int, n: int = N_TREES) -> list[tuple[str, str, object]]:
    """(id, family, estimator) for the n trees of a cell, in training order."""
    BootstrapTree = _bootstrap_tree_class()
    return [("T%03d" % (k + 1), "TREE", BootstrapTree(random_state=s, max_features=MAX_FEATURES,
                                                      min_samples_leaf=MIN_SAMPLES_LEAF))
            for k, s in enumerate(tree_seeds(seed, n))]
