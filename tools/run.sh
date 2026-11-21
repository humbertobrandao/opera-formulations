#!/usr/bin/env bash
# Run a command of the opf package inside one of the images, with the
# provenance variables that every result records: the commit of the checked-out
# code, whether the tree is dirty, the image that actually runs and the host.
#
#   tools/run.sh env
#   tools/run.sh smoke --size both
#   IMAGE=opera-formulations:gurobi tools/run.sh smoke --size both
#
# Timed runs (plan 009, Section 9.5): at most six at a time, each pinned to the
# two logical CPUs of one physical performance core, with the same memory cap:
#   PINNED_CORES=0,1 tools/run.sh ...      (core pairs come from `lscpu -e`)
#   MEMORY_LIMIT=8g is the default cap of every container (swap disabled).
#
# Every experiment runs detached from the terminal, so the SSH session or the
# laptop can be closed; the log stays in results/logs/:
#   nohup tools/run.sh smoke --size both > results/logs/smoke-highs.log 2>&1 &
#   tail -f results/logs/smoke-highs.log
set -euo pipefail
cd "$(dirname "$0")/.."
IMAGE="${IMAGE:-opera-formulations:highs}"
MEMORY_LIMIT="${MEMORY_LIMIT:-8g}"
GIT_COMMIT="$(git rev-parse HEAD)"
# Dirty means a tracked file was modified. Untracked files are ignored: during a
# campaign the results written so far are untracked until they are committed.
GIT_DIRTY="$([ -z "$(git status --porcelain --untracked-files=no)" ] && echo false || echo true)"
IMAGE_ID="$(docker image inspect -f '{{.Id}}' "$IMAGE")"
CPUSET=()
if [ -n "${PINNED_CORES:-}" ]; then CPUSET=(--cpuset-cpus "$PINNED_CORES"); fi
# The container runs as the calling user, so that files written through the
# volumes belong to that user and git can manage them.
RUN_AS="$(id -u):$(id -g)"
# Attach a terminal only when there is one; under nohup or a scheduler there is none.
TTY=()
if [ -t 0 ] && [ -t 1 ]; then TTY=(-it); fi
# Named containers (tools/campaign.py) can be stopped by name.
NAME=()
if [ -n "${CONTAINER_NAME:-}" ]; then NAME=(--name "$CONTAINER_NAME"); fi
# Gurobi license: the WLS file stays on the host and is mounted read-only. It is
# never copied into the image, the repository or any log.
LICENSE_MOUNT=()
GUROBI_LICENSE="${GUROBI_LICENSE:-$HOME/.gurobi/gurobi.lic}"
if [[ "$IMAGE" == *gurobi* ]]; then
  if [ ! -r "$GUROBI_LICENSE" ]; then
    echo "run.sh: Gurobi license not readable at $GUROBI_LICENSE (set GUROBI_LICENSE)" >&2
    exit 2
  fi
  LICENSE_MOUNT=(-v "$GUROBI_LICENSE:/opt/gurobi/gurobi.lic:ro" -e GRB_LICENSE_FILE=/opt/gurobi/gurobi.lic
                 -e GUROBI_LICENSE_NAME="$(basename "$GUROBI_LICENSE")")
fi
mkdir -p data results results/logs
exec docker run --rm --user "$RUN_AS" "${NAME[@]}" "${TTY[@]}" "${CPUSET[@]}" "${LICENSE_MOUNT[@]}" \
  --memory "$MEMORY_LIMIT" --memory-swap "$MEMORY_LIMIT" \
  -e GIT_COMMIT="$GIT_COMMIT" -e GIT_DIRTY="$GIT_DIRTY" -e IMAGE_NAME="$IMAGE" -e IMAGE_ID="$IMAGE_ID" \
  -e HOST_NAME="$(hostname)" -e PINNED_CORES="${PINNED_CORES:-}" -e MEMORY_LIMIT="$MEMORY_LIMIT" -e HOME=/tmp \
  -e OMP_NUM_THREADS=1 -e OPENBLAS_NUM_THREADS=1 -e MKL_NUM_THREADS=1 -e NUMBA_NUM_THREADS=1 \
  --ulimit nofile=65536:65536 \
  -v "$PWD/data:/work/data" -v "$PWD/results:/work/results" \
  -w /work "$IMAGE" python -m opf "$@"
