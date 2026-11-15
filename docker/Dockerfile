# Three targets:
#
#   highs   environment of record. Anyone can build it without a license; it
#           builds the instances, runs the combinatorial methods and the HiGHS
#           baselines, and reproduces every number of the article.
#   gurobi  highs plus gurobipy 14.0.0. The WLS license file is mounted read-only
#           at run time by tools/run.sh and is never copied into the image.
#   cplex   derived from a local image that already contains IBM CPLEX Studio
#           22.1.1 (built from the user's own installer). It holds proprietary
#           software: build it locally and never push it to any registry.
#
# Build (from the repository root):
#   docker build -f docker/Dockerfile --target highs  -t opera-formulations:highs .
#   docker build -f docker/Dockerfile --target gurobi -t opera-formulations:gurobi .
#   docker build -f docker/Dockerfile --target cplex  --build-arg BASE=opera-mlc-cplex:latest \
#       -t opera-formulations:cplex .
#
# Every build runs the test suite; a failing test stops the build.

# Declared before the first FROM so that both the legacy builder and BuildKit
# accept it in the FROM of the cplex stage.
ARG BASE=opera-mlc-cplex:latest

# python:3.11.15-slim-bookworm, linux/amd64, pinned by digest
FROM python@sha256:77923445c077d8eb971b14b2b114a1d9cd4a87edb4c75654820ca4832ee8cb15 AS highs
WORKDIR /work
COPY requirements-highs.txt .
RUN pip install --no-cache-dir -r requirements-highs.txt \
 && pip freeze > /work/environment-lock.txt
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
COPY tests/ tests/
COPY tools/ tools/
RUN pip install --no-cache-dir --no-deps -e . \
 && python -m pytest -q
CMD ["python", "-m", "opf", "env"]

FROM highs AS gurobi
COPY requirements-gurobi.txt .
# The tests run here with the size-limited license that ships with gurobipy;
# the full license only exists at run time.
RUN pip install --no-cache-dir -r requirements-gurobi.txt \
 && pip freeze > /work/environment-lock.txt \
 && python -m pytest -q
ENV GRB_LICENSE_FILE=/opt/gurobi/gurobi.lic
CMD ["python", "-m", "opf", "env"]

FROM ${BASE} AS cplex
WORKDIR /work
COPY requirements-cplex.txt .
RUN pip install --no-cache-dir -r requirements-cplex.txt \
 && python -c "import cplex; print('cplex', cplex.Cplex().get_version())" \
 && pip freeze > /work/environment-lock.txt
COPY pyproject.toml README.md LICENSE ./
COPY src/ src/
COPY tests/ tests/
COPY tools/ tools/
RUN pip install --no-cache-dir --no-deps -e . \
 && python -m pytest -q
CMD ["python", "-m", "opf", "env"]
