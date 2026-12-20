#!/usr/bin/env bash
# Check every certificate of the article with the independent verifier, in eight
# untimed processes on the efficiency cores (CPUs 12 to 19). Each process takes
# one record in eight of every campaign (--every 8 --offset k). Run from the
# repository root, detached, when no timed campaign runs:
#   nohup tools/verify_all.sh > results/logs/verify_all.log 2>&1 &
set -uo pipefail
cd "$(dirname "$0")/.."
CAMPAIGNS="results/campaigns/avaliacao results/campaigns/verdade-avaliacao results/campaigns/desenvolvimento
results/campaigns/ablacoes results/campaigns/certificados-raiz results/campaigns/apoio results/campaigns/apoio-orfaos"
mkdir -p results/logs results/verificacao
pids=()
for k in 0 1 2 3 4 5 6 7; do
  PINNED_CORES=$((12 + k)) tools/run.sh verify-certificates $CAMPAIGNS --every 8 --offset $k \
    --out results/verificacao/parte_$k.json > results/logs/verify_$k.log 2>&1 &
  pids+=($!)
done
fail=0
for p in "${pids[@]}"; do wait "$p" || fail=1; done
python3 - <<'PY'
import glob, json
tot, ok, bad = 0, 0, []
for p in sorted(glob.glob("results/verificacao/parte_*.json")):
    for c in json.load(open(p)):
        tot += c["certificados"]; ok += c["validos"]; bad += c["falhas"]
print(f"certificates checked: {tot}; VALIDO: {ok}; failures: {len(bad)}")
for f in bad[:20]:
    print("  FAIL", f)
PY
exit $fail
