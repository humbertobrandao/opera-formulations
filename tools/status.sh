#!/usr/bin/env bash
# Is anything still running, and how did the latest runs end? One screen.
#
#   tools/status.sh          containers of this project, then the end of the 6 newest logs
#   tools/status.sh 10       the 10 newest logs
#
# A log of a finished command ends with its summary line ('done:', 'PASS',
# 'FAIL'); a log whose container is still listed above is still running.
cd "$(dirname "$0")/.."
N="${1:-6}"
echo "== running containers of opera-formulations"
RUNNING="$(docker ps --filter ancestor=opera-formulations:highs --filter ancestor=opera-formulations:gurobi \
  --format '{{.RunningFor}} | {{.Command}}' 2>/dev/null)"
if [ -z "$RUNNING" ]; then
  echo "nothing running: the latest batch has finished"
else
  echo "$RUNNING"
  echo "(still running: wait, then call tools/status.sh again)"
fi
echo
echo "== campaigns (jobs with a record / planned)"
python3 tools/campaign.py progress 2>/dev/null || echo "no campaign yet"
echo
echo "== newest logs in results/logs (last line of each)"
ls -t results/logs/*.log 2>/dev/null | head -n "$N" | while read -r f; do
  printf '%s  [%s]\n    %s\n' "$(basename "$f")" "$(date -r "$f" '+%d/%m %H:%M')" "$(tail -n 1 "$f")"
done
