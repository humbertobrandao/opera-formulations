"""Classifier pools (specification Section 1.6).

The oaml_* modules are verbatim copies of opera-audit-ml at commit 37818a2
(src/opera_audit_ml/data/{registry,download,parse,partition}.py and
src/opera_audit_ml/pool/{configs,train}.py), with only their relative imports
renamed, so that partitions, preprocessing and calibration are the ones that
produced the archived registers. New code lives in sources.py (the six
evaluation datasets added by decision PO-D36), trees.py (the pool of 100
bootstrap trees), cells.py (one cell: dataset, seed, kind) and gate.py (the
gate of delivery 1b).
"""
