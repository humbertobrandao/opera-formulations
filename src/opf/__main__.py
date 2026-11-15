"""Command-line entry point.

    python -m opf env                      versions of Python, packages and solver back ends,
                                           and the provenance variables set by tools/run.sh
    python -m opf smoke [--size small|large|both] [--solvers highs,gurobi,cplex] [--seed 0]
                                           solve the same knapsack with every back end and
                                           check each answer in integer arithmetic

Exit code 0 means success; 1 means a check failed or a requested back end is missing.
"""

from __future__ import annotations

import argparse
import os
import platform
import sys

from . import __version__
from .log import say
from . import solvers

SMALL_N = 16      # enumerable: 65,536 subsets
LARGE_N = 2500    # above the 2,000-variable limit of the size-limited Gurobi
                  # license and the 1,000-variable limit of the CPLEX community edition


def cmd_env(_args) -> int:
    say("env", f"opf {__version__} on Python {platform.python_version()} ({platform.machine()})")
    for dist in ("numpy", "scipy", "highspy", "gurobipy", "pyyaml", "zstandard"):
        say("env", f"{dist:10s} {solvers._version(dist) or 'not installed'}")
    for name, version in solvers.available().items():
        say("env", f"solver {name:7s} {version or 'not available'}")
    lic = os.environ.get("GRB_LICENSE_FILE")
    if lic:
        # Only whether the file is there; its content is never printed.
        say("env", f"GRB_LICENSE_FILE set, file {'readable' if os.access(lic, os.R_OK) else 'NOT readable'}")
    for var in ("GIT_COMMIT", "GIT_DIRTY", "IMAGE_NAME", "IMAGE_ID", "HOST_NAME", "PINNED_CORES"):
        say("env", f"{var:12s} {os.environ.get(var) or '-'}")
    say("env", f"logical CPUs visible: {len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else os.cpu_count()}")
    return 0


def cmd_smoke(args) -> int:
    present = {k for k, v in solvers.available().items() if v}
    if args.solvers:
        wanted = [s.strip() for s in args.solvers.split(",") if s.strip()]
        unknown = [s for s in wanted if s not in solvers.BACKENDS]
        if unknown:
            say("smoke", f"FAIL unknown back end(s): {', '.join(unknown)}")
            return 1
    else:
        wanted = [s for s in solvers.BACKENDS if s in present]
    failures = 0
    for s in wanted:
        if s not in present:
            say("smoke", f"FAIL {s}: requested but not available in this image")
            failures += 1
    runnable = [s for s in wanted if s in present]
    sizes = {"small": [SMALL_N], "large": [LARGE_N], "both": [SMALL_N, LARGE_N]}[args.size]
    for n in sizes:
        tag = f"smoke n={n} seed={args.seed}"
        kp = solvers.make_knapsack(n, args.seed)
        say(tag, f"start: {len(runnable)} back end(s): {', '.join(runnable) or 'none'}")
        reference, source = None, None
        if n <= 20:
            reference, source = solvers.optimum_by_enumeration(kp), "enumeration"
            say(tag, f"reference optimum {reference} by enumeration")
        for s in runnable:
            res = solvers.solve(s, kp)
            if res.value is None:
                say(tag, f"FAIL {s}: {res.status} ({res.seconds:.2f} s)")
                failures += 1
                continue
            if reference is None:
                reference, source = res.value, s
                say(tag, f"reference value {reference} taken from {s}")
            ok = res.value == reference
            failures += 0 if ok else 1
            say(tag, f"{'PASS' if ok else 'FAIL'} {s}: value {res.value} vs {reference} ({source}), "
                     f"{res.seconds:.2f} s")
        say(tag, "end")
    say("smoke", f"done: {failures} failure(s)")
    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="opf", description="opera-formulations command line")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("env", help="versions and provenance")
    p = sub.add_parser("smoke", help="knapsack smoke test on every back end")
    p.add_argument("--size", choices=["small", "large", "both"], default="small")
    p.add_argument("--solvers", default="", help="comma-separated list; default: all available")
    p.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)
    return {"env": cmd_env, "smoke": cmd_smoke}[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
