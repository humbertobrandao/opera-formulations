"""Canonical integer instance and its hash (specification Section 1.4; test 18, second part)."""

import numpy as np
import pytest

from opf import canonical
from opf.instance import Payoffs, aggregate, build_instance, profiles_from_weights


def sample_profiles():
    return profiles_from_weights(np.array([[0, 8], [4, 0], [1, 4]]), np.array([4, 4, -3]))


def test_round_trip_keeps_every_field_and_the_hash(tmp_path):
    prof = sample_profiles()
    path = str(tmp_path / "inst.bin")
    h = canonical.write(prof, path)
    back, h_read = canonical.read(path)
    assert h == h_read == canonical.instance_hash(prof) == canonical.instance_hash(back)
    assert back.A.tolist() == prof.A.tolist()
    assert back.w.tolist() == prof.w.tolist()
    assert back.n_pos.tolist() == prof.n_pos.tolist() and back.n_neg.tolist() == prof.n_neg.tolist()
    assert back.payoffs == prof.payoffs


def test_same_record_gives_the_same_hash_twice():
    rng = np.random.default_rng(5)
    prob = rng.random((300, 6))
    y = (rng.random(300) < 0.3).astype(np.int64)
    for rep in ("B", "P", "R"):
        for D in (10, 100, 1000):
            for rho in (1, 5, 20):
                pay = Payoffs.from_ratio(rho, "FN")
                h1 = canonical.instance_hash(build_instance(prob, y, rep, D, pay).profiles)
                h2 = canonical.instance_hash(build_instance(prob.copy(), y.copy(), rep, D, pay).profiles)
                assert h1 == h2


def test_row_order_of_the_cases_does_not_change_the_hash():
    rng = np.random.default_rng(6)
    A = rng.integers(0, 5, size=(80, 4))
    y = (rng.random(80) < 0.5).astype(np.int64)
    perm = rng.permutation(80)
    pay = Payoffs(5, 1)
    assert canonical.instance_hash(aggregate(A, y, pay)) == canonical.instance_hash(aggregate(A[perm], y[perm], pay))


def test_any_change_changes_the_hash():
    prof = sample_profiles()
    h = canonical.instance_hash(prof)
    other = profiles_from_weights(np.array([[0, 8], [4, 0], [1, 5]]), np.array([4, 4, -3]))
    assert canonical.instance_hash(other) != h
    other = profiles_from_weights(np.array([[0, 8], [4, 0], [1, 4]]), np.array([4, 4, -2]))
    assert canonical.instance_hash(other) != h
    A = np.array([[0, 8], [4, 0], [1, 4]]); y = np.array([1, 1, 0])
    assert canonical.instance_hash(aggregate(A, y, Payoffs(2, 1))) != canonical.instance_hash(aggregate(A, y, Payoffs(1, 1)))


def corrupt(data: bytes, offset: int, value: int) -> bytes:
    return data[:offset] + int(value).to_bytes(8, "little", signed=True) + data[offset + 8:]


def test_invalid_files_are_rejected():
    prof = sample_profiles()
    data = canonical.to_bytes(prof)
    body = 8 + 48
    with pytest.raises(ValueError):
        canonical.from_bytes(b"XXXXXXXX" + data[8:])
    with pytest.raises(ValueError):
        canonical.from_bytes(data[:-1])
    with pytest.raises(ValueError):          # rows out of order: first row becomes (9, 8)
        canonical.from_bytes(corrupt(data, body, 9))
    with pytest.raises(ValueError):          # duplicate rows: second row becomes (0, 8)
        canonical.from_bytes(corrupt(corrupt(data, body + 16, 0), body + 24, 8))
    with pytest.raises(ValueError):          # weight zero: profile 0 gets n_neg = 4 (a = b = 1)
        canonical.from_bytes(corrupt(data, body + 8 * (6 + 3), 4))
    with pytest.raises(ValueError):          # negative score
        canonical.from_bytes(corrupt(data, body, -1))
