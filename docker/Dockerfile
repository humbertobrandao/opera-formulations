# Two targets:
#
#   highs   environment of record. Anyone can build it without a license; it
#           builds the instances, runs the combinatorial methods, the verifier
#           and the HiGHS tests, and checks every certificate of the article.
#   gurobi  highs plus gurobipy 14.0.0, for the integer programming comparators.
#           The WLS license file is mounted read-only at run time by
#           tools/run.sh and is never copied into the image.
#
# Build (from the repository root):
#   docker build -f docker/Dockerfile --target highs  -t opera-formulations:highs .
#   docker build -f docker/Dockerfile --target gurobi -t opera-formulations:gurobi .
#
# Every build runs the test suite; a failing test stops the build.

# python:3.11.15-slim-bookworm, linux/amd64, pinned by digest
FROM python@sha256:77923445c077d8eb971b14b2b114a1d9cd4a87edb4c75654820ca4832ee8cb15 AS highs
WORKDIR /work
# One thread everywhere, also in the build and in any container started without
# tools/run.sh: numerical libraries (OpenBLAS, OpenMP, MKL) and Numba never fan
# out over the machine's cores (project rule: one thread per run).
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMBA_NUM_THREADS=1
# Numba compiles the hot loops once, during the build (the test suite calls every
# compiled function), into a cache that the runs reuse; compilation never falls
# inside a timed run. The directory is writable by the unprivileged run user.
ENV NUMBA_CACHE_DIR=/opt/numba-cache
RUN mkdir -p /opt/numba-cache && chmod 0777 /opt/numba-cache
COPY requirements-highs.txt .
RUN pip install --no-cache-dir -r requirements-highs.txt \
 && pip freeze > /work/environment-lock.txt
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
COPY tests/ tests/
COPY tools/ tools/
RUN pip install --no-cache-dir --no-deps -e . \
 && python -m pytest -q \
 && chmod -R a+rwX /opt/numba-cache
CMD ["python", "-m", "opf", "env"]

FROM highs AS gurobi
COPY requirements-gurobi.txt .
# The tests run here with the size-limited license that ships with gurobipy.
# GRB_LICENSE_FILE is not set in the image: tools/run.sh sets it together with
# the read-only mount of the WLS file. Without the mount (a plain docker run),
# gurobipy falls back to the size-limited license instead of failing.
RUN pip install --no-cache-dir -r requirements-gurobi.txt \
 && pip freeze > /work/environment-lock.txt \
 && python -m pytest -q \
 && chmod -R a+rwX /opt/numba-cache
CMD ["python", "-m", "opf", "env"]
