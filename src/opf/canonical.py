"""Canonical integer instance: the object of every query and every proof.

A decision instance is fully described by m, the payoffs a and b, and the list
of profiles in canonical order (lexicographically increasing rows), each with
its row A_g and its counts n_g+ and n_g- (profiles of weight zero removed).
Probabilities, D, the representation and the record are provenance, not part
of the instance: two records that give the same integer instance pose the same
mathematical question.

Binary format, version 1 (all integers little-endian int64):

    magic    8 bytes   b"OPFINST1"
    header   6 int64   version (1), m, a, b, N, reserved (0)
    A        N*m int64 profile rows, row-major, in canonical order
    n_pos    N int64   positive cases of each profile
    n_neg    N int64   negative cases of each profile

hash_instancia is the SHA-256 of these bytes. Reading checks every structural
rule (exact length, canonical order, nonnegative scores and counts, nonzero
weights), so a file that passes describes a valid instance whatever its origin.
Cases in profiles of weight zero are not part of the instance, so the case
counts of profiles read back exclude them; the utility target K is stored in
the query registry, never recomputed from this file.
"""

from __future__ import annotations

import hashlib

import numpy as np

from .instance import Payoffs, Profiles, check_int_bounds

MAGIC = b"OPFINST1"
VERSION = 1
_LE = np.dtype("<i8")


def to_bytes(prof: Profiles) -> bytes:
    """Serialize the profiles of an instance in the canonical binary format."""
    A = np.ascontiguousarray(prof.A, dtype=_LE)
    header = np.array([VERSION, prof.m, prof.payoffs.a, prof.payoffs.b, prof.N, 0], dtype=_LE)
    return b"".join([MAGIC, header.tobytes(), A.tobytes(),
                     np.asarray(prof.n_pos, dtype=_LE).tobytes(), np.asarray(prof.n_neg, dtype=_LE).tobytes()])


def instance_hash(prof: Profiles) -> str:
    """hash_instancia: SHA-256 of the canonical bytes."""
    return hashlib.sha256(to_bytes(prof)).hexdigest()


def write(prof: Profiles, path: str) -> str:
    """Write the canonical file and return its hash."""
    data = to_bytes(prof)
    with open(path, "wb") as fh:
        fh.write(data)
    return hashlib.sha256(data).hexdigest()


def from_bytes(data: bytes) -> Profiles:
    """Parse and validate canonical bytes; raises ValueError on any violation."""
    if len(data) < len(MAGIC) + 48 or data[:len(MAGIC)] != MAGIC:
        raise ValueError("not a canonical instance file (bad magic)")
    version, m, a, b, N, reserved = (int(v) for v in np.frombuffer(data, dtype=_LE, count=6, offset=len(MAGIC)))
    if version != VERSION or reserved != 0:
        raise ValueError(f"unsupported canonical format version {version}")
    if m < 0 or N < 0 or a <= 0 or b <= 0:
        raise ValueError("invalid header: m and N must be nonnegative, a and b positive")
    body = len(MAGIC) + 48
    expected = body + 8 * (N * m + 2 * N)
    if len(data) != expected:
        raise ValueError(f"file has {len(data)} bytes, header implies {expected}")
    A = np.frombuffer(data, dtype=_LE, count=N * m, offset=body).astype(np.int64).reshape(N, m)
    n_pos = np.frombuffer(data, dtype=_LE, count=N, offset=body + 8 * N * m).astype(np.int64)
    n_neg = np.frombuffer(data, dtype=_LE, count=N, offset=body + 8 * (N * m + N)).astype(np.int64)
    if (A < 0).any() or (n_pos < 0).any() or (n_neg < 0).any():
        raise ValueError("scores and counts must be nonnegative")
    w = a * n_pos - b * n_neg
    if (w == 0).any():
        raise ValueError("profiles of weight zero must not be present")
    if N > 1 and m > 0:
        # Strictly increasing rows in lexicographic order: canonical and without duplicates.
        diff = A[1:] - A[:-1]
        nonzero = diff != 0
        first = np.argmax(nonzero, axis=1)
        has = nonzero.any(axis=1)
        if not has.all() or (diff[np.arange(N - 1), first] <= 0).any():
            raise ValueError("profile rows are not strictly increasing in lexicographic order")
    elif N > 1:
        raise ValueError("with m = 0 there is at most one profile")
    prof = Profiles(A=A, w=w, n_pos=n_pos, n_neg=n_neg, payoffs=Payoffs(a, b),
                    n_cases=int(n_pos.sum() + n_neg.sum()), n_cases_pos=int(n_pos.sum()))
    check_int_bounds(prof)
    return prof


def read(path: str) -> tuple[Profiles, str]:
    """Read a canonical file; returns the profiles and the hash of the bytes read."""
    with open(path, "rb") as fh:
        data = fh.read()
    return from_bytes(data), hashlib.sha256(data).hexdigest()
