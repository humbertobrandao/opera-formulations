"""Instances: score matrices B, P and R, payoffs, and aggregation into profiles.

A record has n labelled audit cases and m classifiers. Each classifier gives a
calibrated probability p_ij of the positive class. Three integer score matrices
are built from these probabilities, always in the same order: P first, then B
and R from P with the same resolution D.

    P_ij = min(floor(D * p_ij + 1e-9), D)          quantized probability
    B_ij = 1[P_ij >= ceil(b * D / (a + b))]         vote, cut set by the payoffs
    R_ij = #{h : P_hj <= P_ij} - 1                  upper rank inside the audit set

These are exactly the rules of the archived audit registers, so the matrices
rebuilt here match the archived ones element by element (see check_matrices).
The quantization is done in float64 on purpose: the tolerance is part of the
definition of the instance, and exact rational arithmetic would give a
different matrix when D * p falls less than 1e-9 below an integer.

Flagging a positive case gains a, flagging a negative case costs b (positive
integers). Identical rows of A form a profile g with integer weight
w_g = a * n_g+ - b * n_g-. Profiles of weight zero are removed: they never
change the utility. The relative utility of a rule (x, t) is

    V(x, t) = sum_g w_g * 1[A_g x >= t],

which equals a*TP - b*FP. Profiles are kept in lexicographic order of their
rows, the canonical order used by certificates.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction

import numpy as np

# Every product and sum used by the methods must stay below this bound; above
# it the computation has to switch to arbitrary precision integers.
INT_LIMIT = 2 ** 62

REPRESENTATIONS = ("B", "P", "R")


# ---------------------------------------------------------------------------
# Payoffs
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Payoffs:
    """Gain a per flagged positive and cost b per flagged negative."""

    a: int
    b: int

    def __post_init__(self):
        if int(self.a) != self.a or int(self.b) != self.b or self.a <= 0 or self.b <= 0:
            raise ValueError("payoffs a and b must be positive integers")

    @staticmethod
    def from_ratio(rho: int, expensive: str) -> "Payoffs":
        """(a, b) = (rho, 1) when a false negative is the expensive error,
        (1, rho) when a false positive is."""
        side = str(expensive).upper()
        if side == "FN":
            return Payoffs(int(rho), 1)
        if side == "FP":
            return Payoffs(1, int(rho))
        raise ValueError(f"expensive error must be FN or FP, got {expensive!r}")

    @property
    def tau(self) -> Fraction:
        """Cost-sensitive cut for votes, tau = b / (a + b)."""
        return Fraction(self.b, self.a + self.b)


# ---------------------------------------------------------------------------
# Score matrices
# ---------------------------------------------------------------------------

def quantize(prob: np.ndarray, D: int) -> np.ndarray:
    """P = min(floor(D * p + 1e-9), D), computed in float64 exactly like that."""
    if int(D) != D or D <= 0:
        raise ValueError("D must be a positive integer")
    p = np.asarray(prob, dtype=np.float64)
    if p.size and (np.isnan(p).any() or p.min() < 0.0 or p.max() > 1.0):
        raise ValueError("probabilities must lie in [0, 1]")
    A = np.floor(D * p + 1e-9).astype(np.int64)
    return np.minimum(A, int(D))


def vote_cut(D: int, payoffs: Payoffs) -> int:
    """Integer cut ceil(b * D / (a + b)), in integer arithmetic."""
    num, den = payoffs.b * int(D), payoffs.a + payoffs.b
    return -(-num // den)


def binarize(P: np.ndarray, D: int, payoffs: Payoffs) -> np.ndarray:
    """B_ij = 1[P_ij >= ceil(b * D / (a + b))]."""
    return (np.asarray(P, dtype=np.int64) >= vote_cut(D, payoffs)).astype(np.int64)


def upper_ranks(P: np.ndarray) -> np.ndarray:
    """R_ij = #{h : P_hj <= P_ij} - 1, column by column, inside the given rows.
    Tied values share the largest rank of their block: (5, 5, 7) -> (1, 1, 2)."""
    A = np.asarray(P, dtype=np.int64)
    R = np.empty_like(A)
    for j in range(A.shape[1]):
        col_sorted = np.sort(A[:, j])
        R[:, j] = np.searchsorted(col_sorted, A[:, j], side="right") - 1
    return R


def score_matrix(prob: np.ndarray, representation: str, D: int, payoffs: Payoffs) -> np.ndarray:
    """The matrix of one representation, built from the probabilities."""
    rep = representation.upper()
    if rep not in REPRESENTATIONS:
        raise ValueError(f"representation must be one of {REPRESENTATIONS}, got {representation!r}")
    P = quantize(prob, D)
    if rep == "P":
        return P
    if rep == "B":
        return binarize(P, D, payoffs)
    return upper_ranks(P)


# ---------------------------------------------------------------------------
# Profiles
# ---------------------------------------------------------------------------

@dataclass
class Profiles:
    """Distinct rows of A with nonzero weight, in lexicographic order.

    A       (N, m) int64   one row per profile
    w       (N,)   int64   a * n_pos - b * n_neg, never zero
    n_pos   (N,)   int64   positive cases in the profile
    n_neg   (N,)   int64   negative cases in the profile
    """

    A: np.ndarray
    w: np.ndarray
    n_pos: np.ndarray
    n_neg: np.ndarray
    payoffs: Payoffs
    n_cases: int
    n_cases_pos: int
    zero_weight_rows: int = 0
    meta: dict = field(default_factory=dict)

    @property
    def N(self) -> int:
        return int(self.w.size)

    @property
    def m(self) -> int:
        return int(self.A.shape[1])

    @property
    def positive(self) -> np.ndarray:
        return np.flatnonzero(self.w > 0)

    @property
    def negative(self) -> np.ndarray:
        return np.flatnonzero(self.w < 0)

    @property
    def h_free(self) -> int:
        """Trivial upper bound by profiles: sum of the positive weights."""
        return int(self.w[self.w > 0].sum())

    @property
    def h_obs(self) -> int:
        """Trivial upper bound by cases: a * n_pos. Never below h_free."""
        return int(self.payoffs.a * self.n_cases_pos)

    @property
    def q(self) -> np.ndarray:
        """Total score of each profile when every column is selected."""
        return self.A.sum(axis=1)

    @property
    def Q(self) -> int:
        return int(self.q.max()) if self.N else 0


def aggregate(A: np.ndarray, y: np.ndarray, payoffs: Payoffs) -> Profiles:
    """Group identical rows of A into profiles and drop those of weight zero."""
    A = np.asarray(A, dtype=np.int64)
    y = np.asarray(y, dtype=np.int64).reshape(-1)
    if A.ndim != 2 or A.shape[0] != y.size:
        raise ValueError("A must be (n, m) and y must have n labels")
    if not np.isin(y, (0, 1)).all():
        raise ValueError("labels must be 0 or 1")
    if (A < 0).any():
        raise ValueError("scores must be nonnegative")
    rows, inverse = np.unique(A, axis=0, return_inverse=True)
    inverse = inverse.reshape(-1)
    n_pos = np.bincount(inverse[y == 1], minlength=rows.shape[0]).astype(np.int64)
    n_neg = np.bincount(inverse[y == 0], minlength=rows.shape[0]).astype(np.int64)
    w = payoffs.a * n_pos - payoffs.b * n_neg
    keep = w != 0
    prof = Profiles(A=rows[keep], w=w[keep], n_pos=n_pos[keep], n_neg=n_neg[keep], payoffs=payoffs,
                    n_cases=int(y.size), n_cases_pos=int(y.sum()), zero_weight_rows=int((~keep).sum()))
    check_int_bounds(prof)
    return prof


def profiles_from_weights(A: np.ndarray, w: np.ndarray) -> Profiles:
    """Profiles given directly by rows and integer weights (synthetic instances).
    Payoffs are a = b = 1, so a weight w stands for |w| cases of its sign.
    Rows are merged and reordered exactly as aggregate would do."""
    A = np.asarray(A, dtype=np.int64)
    w = np.asarray(w, dtype=np.int64).reshape(-1)
    if A.ndim != 2 or A.shape[0] != w.size:
        raise ValueError("A must be (N, m) and w must have N weights")
    reps = np.abs(w)
    rows = np.repeat(A, reps, axis=0)
    y = np.repeat((w > 0).astype(np.int64), reps)
    if rows.shape[0] == 0:
        rows = np.zeros((0, A.shape[1]), dtype=np.int64)
    return aggregate(rows, y, Payoffs(1, 1))


class IntegerBoundError(OverflowError):
    """An instance whose sums could reach 2**62. It is refused, never computed
    approximately; the run registry records the failure code below."""

    code = "estouro_inteiro"


def int_bounds(prof: Profiles) -> dict:
    """Upper bounds of the largest sums and products the methods compute.

    score          largest A_g x:                    m * max A
    weight         largest |w_g|:                    max(a, b) * n
    free bound     H_free and every flow value:      a * n
    pair score     largest |d . x| of a contrast:    m * max A
    branching      sigma_j summed over all pairs:    N+ * N- * max A
    """
    if prof.N == 0:
        return {}
    top = int(prof.A.max()) if prof.A.size else 0
    n, a, b = prof.n_cases, prof.payoffs.a, prof.payoffs.b
    n_pos, n_neg = int((prof.w > 0).sum()), int((prof.w < 0).sum())
    return {"score": prof.m * top, "weight": max(a, b) * n, "free bound": a * n,
            "pair score": prof.m * top, "branching": n_pos * n_neg * top}


def check_int_bounds(prof: Profiles) -> None:
    """Refuse instances whose largest sums could overflow int64 in the methods."""
    for name, value in int_bounds(prof).items():
        if value >= INT_LIMIT:
            raise IntegerBoundError(f"{name} bound {value} reaches 2**62; instance refused ({IntegerBoundError.code})")


# ---------------------------------------------------------------------------
# Instance
# ---------------------------------------------------------------------------

@dataclass
class Instance:
    """One decision instance: a record, a representation, D and payoffs."""

    profiles: Profiles
    representation: str
    D: int
    P_profiles: Profiles      # profiles of P with the same D, for the common reference
    model_ids: tuple = ()
    meta: dict = field(default_factory=dict)


def build_instance(prob: np.ndarray, y: np.ndarray, representation: str, D: int,
                   payoffs: Payoffs, model_ids=(), meta=None) -> Instance:
    A = score_matrix(prob, representation, D, payoffs)
    prof = aggregate(A, y, payoffs)
    P_prof = prof if representation.upper() == "P" else aggregate(quantize(prob, D), y, payoffs)
    return Instance(profiles=prof, representation=representation.upper(), D=int(D),
                    P_profiles=P_prof, model_ids=tuple(model_ids), meta=dict(meta or {}))


# ---------------------------------------------------------------------------
# Audit targets (reference and margin)
# ---------------------------------------------------------------------------

def target_from_margin(v_ref: int, n_cases: int, payoffs: Payoffs, margin: Fraction) -> int:
    """Value K to be beaten: GO iff some rule has V >= K + 1, where
    K = V_ref + floor(p * n * (a + b) / q) for the margin p/q."""
    margin = Fraction(margin)
    if margin < 0:
        raise ValueError("margin must be nonnegative")
    scale = n_cases * (payoffs.a + payoffs.b)
    if abs(margin.numerator * scale) >= INT_LIMIT or abs(int(v_ref)) >= INT_LIMIT:
        raise IntegerBoundError(f"target computation reaches 2**62 ({IntegerBoundError.code})")
    K = int(v_ref) + (margin.numerator * scale) // margin.denominator
    if abs(K) >= INT_LIMIT:
        raise IntegerBoundError(f"target {K} reaches 2**62 ({IntegerBoundError.code})")
    return K
