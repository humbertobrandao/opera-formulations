"""Common frozen screening of a query (specification Section 3.2).

Runs once per query, is the same for every method, and decides which queries
are open. Its limits are deterministic, so the set of open queries is the same
on any machine and under any load:

  * W2 has a budget in evaluations of F, never in seconds;
  * the memory of the pair structures and of the flow is predicted from N+ and
    N- before anything is allocated; above the limit the query is
    'triagem_incompleta' with reason 'memoria_prevista';
  * the global flow runs to the end or to the target; a safety cap (3,600 s by
    default) is the only limit that depends on the machine, and a query that
    reaches it is 'triagem_incompleta' with reason 'teto_de_seguranca' (it is
    run again alone, on a performance core, before being reported so).

Classes, decided in this order:

  GO_imediato         L0 >= K + 1 (the global bound is not computed)
  NO-GO_imediato      the global flow reached tau = H_free - K; the flow was
                      interrupted, so the global bound is only known to be <= K
                      (limite_global_exato = False)
  aberta              the global flow ended below tau: H_mon is exact and
                      L0 <= K < H_mon
  triagem_incompleta  predicted memory above the limit, or safety cap reached

The screening hands the methods only K, the class and the witness.
"""

from __future__ import annotations

import time
from dataclasses import asdict, dataclass

import numpy as np

from . import flow, primal
from .instance import Profiles
from .pairs import PairState, pair_dtype, predicted_bytes

SAFETY_CAP_SECONDS = 3600.0


@dataclass
class Screening:
    classe_inicial: str
    K: int
    L0: int
    testemunha_W2: dict
    orcamento_W2: int | None
    semente_W2: int
    avaliacoes_W2: int
    t_W2_s: float
    t_pares_s: float | None
    t_fluxo_global_s: float | None
    H_livre: int
    limite_global: int | None
    limite_global_exato: bool | None
    pares_forcados_globais: int | None
    memoria_prevista_bytes: int | None
    motivo_triagem_incompleta: str | None

    def as_dict(self) -> dict:
        return asdict(self)


def screen(prof: Profiles, K: int, w2_budget: int | None, w2_seed: int = 0,
           memory_limit_bytes: int | None = None, safety_cap_s: float = SAFETY_CAP_SECONDS,
           keep: dict | None = None) -> Screening:
    """Screen the query 'is there a rule with V >= K + 1?' on one instance.
    When a dict is passed as keep, it receives the W2 rule and, when computed,
    the pair state and the global flow (used to write the one-leaf certificate
    of an immediate NO-GO)."""
    res = primal.run(prof, budget=w2_budget, seed=w2_seed)
    if keep is not None:
        keep["rule"] = res.rule
    witness = {"x": list(res.rule.x), "t": res.rule.t, "sha256": res.witness_hash}
    h_free = prof.h_free
    common = dict(K=int(K), L0=res.rule.value, testemunha_W2=witness, orcamento_W2=w2_budget, semente_W2=w2_seed,
                  avaliacoes_W2=res.evaluations, t_W2_s=res.seconds, H_livre=h_free)
    if res.rule.value >= K + 1:
        return Screening("GO_imediato", t_pares_s=None, t_fluxo_global_s=None, limite_global=None,
                         limite_global_exato=None, pares_forcados_globais=None, memoria_prevista_bytes=None,
                         motivo_triagem_incompleta=None, **common)
    n_pos, n_neg = int((prof.w > 0).sum()), int((prof.w < 0).sum())
    need = predicted_bytes(n_pos, n_neg, np.dtype(pair_dtype(prof)).itemsize)
    if memory_limit_bytes is not None and need > memory_limit_bytes:
        return Screening("triagem_incompleta", t_pares_s=None, t_fluxo_global_s=None, limite_global=None,
                         limite_global_exato=None, pares_forcados_globais=None, memoria_prevista_bytes=need,
                         motivo_triagem_incompleta="memoria_prevista", **common)
    t0 = time.perf_counter()
    state = PairState(prof)
    forced = state.forced()
    t_pairs = time.perf_counter() - t0
    f = np.zeros(forced.shape, dtype=np.int64)
    tau = h_free - K
    t1 = time.perf_counter()
    fr = flow.augment(state.Mmax, state.w_pos, state.c_neg, f, target=max(0, tau), deadline=t1 + safety_cap_s)
    t_flow = time.perf_counter() - t1
    if keep is not None:
        keep["state"], keep["flow"] = state, f
    timing = dict(t_pares_s=t_pairs, t_fluxo_global_s=t_flow, pares_forcados_globais=int(forced.sum()),
                  memoria_prevista_bytes=need)
    if fr.timed_out:
        return Screening("triagem_incompleta", limite_global=None, limite_global_exato=None,
                         motivo_triagem_incompleta="teto_de_seguranca", **timing, **common)
    if fr.value >= tau:
        return Screening("NO-GO_imediato", limite_global=h_free - fr.value, limite_global_exato=False,
                         motivo_triagem_incompleta=None, **timing, **common)
    h_mon = h_free - fr.value                      # maximal flow: exact global bound, > K
    if not (res.rule.value <= K < h_mon):
        raise AssertionError("screening invariant L0 <= K < H_mon violated")
    return Screening("aberta", limite_global=h_mon, limite_global_exato=True,
                     motivo_triagem_incompleta=None, **timing, **common)
