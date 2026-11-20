"""Region bounds: the interval filter L-int and the pair bound L-par
(specification Sections 4.2 to 4.4).

On the subcube Q(F1, F0) the score of profile g lies in [lo_g, hi_g], with
lo_g = sum_{j in F1} A_gj and hi_g = lo_g + sum_{j free} A_gj. Then

    H_int(Q) = max(0, max_t [ sum_{p: hi_p >= t} w_p + sum_{n: lo_n >= t} w_n ]),

an upper bound of max_{x in Q} F(x) that needs no flow (O(N log N)). The pair
bound H_par(Q) <= H_int(Q) is the closure bound of opf.flow on the forced pairs
of opf.pairs. Neither bound is claimed as new: H_int is a plain interval
argument and H_par with F1 empty is the isotonic separation value.
"""

from __future__ import annotations

import numpy as np

from . import flow
from .instance import Profiles
from .pairs import PairState


def score_intervals(prof: Profiles, F1, free) -> tuple[np.ndarray, np.ndarray]:
    lo = prof.A[:, list(F1)].sum(axis=1) if len(F1) else np.zeros(prof.N, dtype=np.int64)
    hi = lo + (prof.A[:, list(free)].sum(axis=1) if len(free) else 0)
    return lo.astype(np.int64), np.asarray(hi, dtype=np.int64)


def h_int(prof: Profiles, F1, F0) -> int:
    """Interval bound of the subcube with F1 fixed at 1 and F0 fixed at 0."""
    if prof.N == 0:
        return 0
    F1, F0 = set(F1), set(F0)
    free = [j for j in range(prof.m) if j not in F1 and j not in F0]
    lo, hi = score_intervals(prof, sorted(F1), free)
    pos, neg = prof.w > 0, prof.w < 0
    # Positives count while t <= hi_p; negatives count while t <= lo_n. The value
    # only changes at t = hi_p + 1 or t = lo_n + 1, so it suffices to test the
    # thresholds t = hi_p and t = lo_n + 1 (and t = 0).
    cand = np.unique(np.concatenate([[0], hi[pos], lo[neg] + 1]))
    hp, wp = hi[pos], prof.w[pos]
    ln, wn = lo[neg], prof.w[neg]
    op, on = np.argsort(hp), np.argsort(ln)
    hp_s, cum_p = hp[op], np.concatenate([[0], np.cumsum(wp[op][::-1])])[::-1]
    ln_s, cum_n = ln[on], np.concatenate([[0], np.cumsum(wn[on][::-1])])[::-1]
    # sum of w over elements with key >= t = suffix sum starting at searchsorted(key, t, 'left').
    vp = cum_p[np.searchsorted(hp_s, cand, side="left")]
    vn = cum_n[np.searchsorted(ln_s, cand, side="left")]
    return int(max(0, int((vp + vn).max())))


def h_par(state: PairState, K: int | None = None, f: np.ndarray | None = None):
    """Pair bound of the current subcube of state, from the flow f (inherited,
    modified in place) or from zero. With K, the flow stops at tau = H_free - K.
    Returns (bound, flow_result, f); the bound is H_free minus the flow value,
    exact when flow_result.maximal."""
    forced = state.forced()
    if f is None:
        f = np.zeros(forced.shape, dtype=np.int64)
    h_free = int(state.w_pos.sum())
    target = None if K is None else max(0, h_free - K)
    res = flow.augment(forced, state.w_pos, state.c_neg, f, target=target)
    return h_free - res.value, res, f
