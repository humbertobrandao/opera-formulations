#!/usr/bin/env bash
# Second part of delivery 14, resumed with the region limit (PO-D64): the
# support blocks first, alone, then the rest of the mechanism sample, then the
# reports. The jobs already recorded are kept; a new launch takes the others.
# Run on the host, detached, after the build and only when no campaign runs:
#   nohup tools/final_part2b.sh > results/logs/final_part2b.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."
SEED="${SEED:-20261211}"
log() { echo "$(date -u '+%Y-%m-%d %H:%M:%S') [final_part2b] $*"; }
stopped() { [ -f "results/campaigns/$1/STOP" ]; }

if [ -n "$(docker ps -q --filter name=opf-)" ]; then
  log "FAIL a campaign container is running; stop it first"; exit 1
fi
if [ ! -f results/apoio/queries.jsonl ]; then
  tools/run.sh support-registry --screen-campaign results/campaigns/triagem-apoio --campaign results/campaigns/avaliacao \
    --out results/apoio/queries.jsonl
fi
if [ ! -d results/campaigns/apoio ]; then
  tools/run.sh support-plan --registry results/apoio/queries.jsonl --campaign results/campaigns/avaliacao \
    --out results/campaigns/apoio --order-seed "$SEED"
fi
log "launching apoio (timed), alone"
python3 tools/campaign.py launch apoio --timed 6 --untimed 0 > results/logs/apoio.log 2>&1
if stopped apoio; then log "campaign apoio stopped: $(cat results/campaigns/apoio/STOP)"; exit 1; fi
log "resuming mecanismo (timed) with the region limit"
python3 tools/campaign.py launch mecanismo --timed 6 --untimed 0 >> results/logs/mecanismo.log 2>&1
if stopped mecanismo; then log "campaign mecanismo stopped: $(cat results/campaigns/mecanismo/STOP)"; exit 1; fi
log "reports"
tools/run.sh support-report --out-dir results/avaliacao/relatorio_apoio > results/logs/relatorio_apoio.log 2>&1
tools/run.sh final-report --campaign results/campaigns/avaliacao --out-dir results/avaliacao/relatorio_final \
  --truth-campaigns results/campaigns/verdade-avaliacao results/campaigns/ablacoes results/campaigns/certificados-raiz \
  > results/logs/relatorio_final.log 2>&1
log "done"
