"""Independent verifier of NO-GO certificates (specification Section 6.2).

This package imports nothing from the solver package opf: it has its own reader
of the canonical instance, its own evaluator of F(x), its own interval bound
and its own contrast computation, so an error in the solver cannot hide itself
by being repeated here.
"""

__version__ = "1.0.0"
