"""The twenty pool configurations of plan 010 Section 3.2, with no hyperparameter search.

Each entry is (id, family, constructor). Random states are derived by the
caller from the cell seed with numpy's SeedSequence, one per configuration,
so that the same seed always trains the same pool. Everything not listed
keeps the default of the pinned scikit-learn version.
"""

from __future__ import annotations

# Families that receive standardized inputs (Section 3.3).
SCALED_FAMILIES = {"LR", "SVM", "MLP", "KNN"}


def pool_configs(random_states: list[int]) -> list[tuple[str, str, object]]:
    # Imported here so that the identifiers below are usable without scikit-learn
    # (the solver image only audits registers already trained).
    from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.naive_bayes import GaussianNB
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.neural_network import MLPClassifier
    from sklearn.svm import LinearSVC

    assert len(random_states) == 20, "twenty random states are needed, one per configuration"
    rs = iter(random_states)
    cfg = []
    for k, C in enumerate([0.1, 1.0, 10.0], start=1):
        cfg.append(("LR%d" % k, "LR", LogisticRegression(penalty="l2", C=C, solver="lbfgs", max_iter=2000, random_state=next(rs))))
    for k, (mf, msl) in enumerate([("sqrt", 1), (0.5, 1), ("sqrt", 5)], start=1):
        cfg.append(("RF%d" % k, "RF", RandomForestClassifier(n_estimators=300, max_features=mf, min_samples_leaf=msl,
                                                              max_depth=None, n_jobs=1, random_state=next(rs))))
    for k, (mf, msl) in enumerate([("sqrt", 1), (1.0, 5)], start=1):
        cfg.append(("ET%d" % k, "ET", ExtraTreesClassifier(n_estimators=300, max_features=mf, min_samples_leaf=msl,
                                                            max_depth=None, n_jobs=1, random_state=next(rs))))
    for k, leaves in enumerate([15, 31, 63], start=1):
        cfg.append(("HGB%d" % k, "HGB", HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, max_leaf_nodes=leaves,
                                                                        min_samples_leaf=20, l2_regularization=1.0,
                                                                        early_stopping=False, random_state=next(rs))))
    for k, vs in enumerate([1e-9, 1e-6], start=1):
        next(rs)  # Naive Bayes is deterministic; the state is consumed to keep the alignment
        cfg.append(("NB%d" % k, "NB", GaussianNB(var_smoothing=vs)))
    for k, nn in enumerate([5, 25], start=1):
        next(rs)
        cfg.append(("KNN%d" % k, "KNN", KNeighborsClassifier(n_neighbors=nn, weights="distance", metric="euclidean", algorithm="brute")))
    for k, layers in enumerate([(50,), (100,), (100, 50)], start=1):
        cfg.append(("MLP%d" % k, "MLP", MLPClassifier(hidden_layer_sizes=layers, activation="relu", solver="adam", alpha=1e-4,
                                                       max_iter=500, early_stopping=False, random_state=next(rs))))
    for k, C in enumerate([0.1, 1.0], start=1):
        cfg.append(("SVM%d" % k, "SVM", LinearSVC(C=C, loss="squared_hinge", penalty="l2", dual=False, max_iter=10000,
                                                   random_state=next(rs))))
    assert len(cfg) == 20
    return cfg


# Identifiers in the order of pool_configs; test_pool checks that the two agree.
POOL_IDS = ["LR1", "LR2", "LR3", "RF1", "RF2", "RF3", "ET1", "ET2", "HGB1", "HGB2", "HGB3",
            "NB1", "NB2", "KNN1", "KNN2", "MLP1", "MLP2", "MLP3", "SVM1", "SVM2"]

# Order of the nested pools of E2 (plan 010 Section 22.2): the first 5 and the first 10.
E2_ORDER = ["LR2", "RF1", "HGB2", "NB1", "SVM1", "ET1", "KNN1", "MLP1", "RF2", "SVM2"] + \
           [i for i in POOL_IDS if i not in {"LR2", "RF1", "HGB2", "NB1", "SVM1", "ET1", "KNN1", "MLP1", "RF2", "SVM2"}]
