#!/usr/bin/env bash
# Second part of delivery 14 (specification 011, Sections 11.3 to 11.9):
# mechanism sample and support blocks, then the reports. Run on the host,
# detached, after the build and only when no timed campaign is running:
#   nohup tools/final_part2.sh > results/logs/final_part2.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."
SEED="${SEED:-20261211}"
log() { echo "$(date -u '+%Y-%m-%d %H:%M:%S') [final_part2] $*"; }
stopped() { [ -f "results/campaigns/$1/STOP" ]; }

if [ ! -d results/campaigns/mecanismo ]; then
  tools/run.sh mechanism-plan --campaign results/campaigns/avaliacao --out results/campaigns/mecanismo --order-seed "$SEED"
fi
if [ ! -d results/campaigns/triagem-apoio ]; then
  tools/run.sh support-screen-plan --campaign results/campaigns/avaliacao --out results/campaigns/triagem-apoio \
    --order-seed "$SEED"
fi
log "launching triagem-apoio (untimed) and mecanismo (timed)"
python3 tools/campaign.py launch triagem-apoio --timed 0 --untimed 8 > results/logs/triagem-apoio.log 2>&1 &
python3 tools/campaign.py launch mecanismo --timed 6 --untimed 0 > results/logs/mecanismo.log 2>&1
wait
for c in triagem-apoio mecanismo; do
  if stopped "$c"; then log "campaign $c stopped: $(cat "results/campaigns/$c/STOP")"; exit 1; fi
done
if [ ! -f results/apoio/queries.jsonl ]; then
  tools/run.sh support-registry --screen-campaign results/campaigns/triagem-apoio --campaign results/campaigns/avaliacao \
    --out results/apoio/queries.jsonl
fi
if [ ! -d results/campaigns/apoio ]; then
  tools/run.sh support-plan --registry results/apoio/queries.jsonl --campaign results/campaigns/avaliacao \
    --out results/campaigns/apoio --order-seed "$SEED"
fi
log "launching apoio (timed)"
python3 tools/campaign.py launch apoio --timed 6 --untimed 0 > results/logs/apoio.log 2>&1
if stopped apoio; then log "campaign apoio stopped: $(cat results/campaigns/apoio/STOP)"; exit 1; fi
log "reports"
tools/run.sh support-report --out-dir results/avaliacao/relatorio_apoio > results/logs/relatorio_apoio.log 2>&1
tools/run.sh final-report --campaign results/campaigns/avaliacao --out-dir results/avaliacao/relatorio_final \
  --truth-campaigns results/campaigns/verdade-avaliacao results/campaigns/ablacoes results/campaigns/certificados-raiz \
  > results/logs/relatorio_final.log 2>&1
log "done"
