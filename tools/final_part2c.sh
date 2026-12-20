#!/usr/bin/env bash
# Second part of delivery 14, after the two fixes of 19/12/2026: the jobs of the
# support blocks closed by a crashed worker (pool cache keyed without its kind)
# run again in campaign apoio-orfaos, then the mechanism sample resumes with the
# reference LP that checks its limit between chunks of pairs, then the reports.
# Run on the host, detached, after the build and only when no campaign runs:
#   nohup tools/final_part2c.sh > results/logs/final_part2c.log 2>&1 &
set -euo pipefail
cd "$(dirname "$0")/.."
log() { echo "$(date -u '+%Y-%m-%d %H:%M:%S') [final_part2c] $*"; }
stopped() { [ -f "results/campaigns/$1/STOP" ]; }

if [ -n "$(docker ps -q --filter name=opf-)" ]; then
  log "FAIL a campaign container is running; stop it first"; exit 1
fi
if [ ! -d results/campaigns/apoio-orfaos ]; then
  JOBS=$(python3 -c "
import json
for l in open('results/campaigns/apoio/runs_coletados.jsonl'):
    r = json.loads(l)
    if r.get('falha') == 'processo_encerrado':
        print(r['job_id'])
")
  log "jobs of apoio closed by a crashed worker: $(echo $JOBS | wc -w)"
  tools/run.sh rerun-plan --campaign results/campaigns/apoio --jobs $JOBS --out results/campaigns/apoio-orfaos
fi
log "launching apoio-orfaos (timed), alone"
python3 tools/campaign.py launch apoio-orfaos --timed 6 --untimed 0 > results/logs/apoio-orfaos.log 2>&1
if stopped apoio-orfaos; then log "campaign apoio-orfaos stopped: $(cat results/campaigns/apoio-orfaos/STOP)"; exit 1; fi
log "resuming mecanismo (timed) with the chunked LP"
python3 tools/campaign.py launch mecanismo --timed 6 --untimed 0 >> results/logs/mecanismo.log 2>&1
if stopped mecanismo; then log "campaign mecanismo stopped: $(cat results/campaigns/mecanismo/STOP)"; exit 1; fi
log "reports"
tools/run.sh support-report --out-dir results/avaliacao/relatorio_apoio > results/logs/relatorio_apoio.log 2>&1
tools/run.sh final-report --campaign results/campaigns/avaliacao --out-dir results/avaliacao/relatorio_final \
  --truth-campaigns results/campaigns/verdade-avaliacao results/campaigns/ablacoes results/campaigns/certificados-raiz \
  > results/logs/relatorio_final.log 2>&1
log "done"
