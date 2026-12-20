#!/usr/bin/env bash
# Fill the worktree of the article branch (ecml_mlj_2027) with the code of main,
# the README of the article, the pools and the records of the campaigns of the
# article. Run from the root of the main checkout, with the worktree already on
# the branch; nothing is committed here.
#   tools/paper_branch.sh ../opera-formulations-ecml
set -euo pipefail
cd "$(dirname "$0")/.."
SRC="$(pwd)"
WT="$(cd "$1" && pwd)"
log() { echo "[paper-branch] $*"; }
[ "$(git -C "$WT" rev-parse --abbrev-ref HEAD)" = "ecml_mlj_2027" ] || { log "FAIL $WT is not on ecml_mlj_2027"; exit 1; }
[ -n "$(docker ps -q --filter name=opf- 2>/dev/null)" ] && { log "FAIL a campaign container is running"; exit 1; }
CAMPAIGNS="pools-arvores pools-heterogeneo triagem-avaliacao avaliacao avaliacao-orfaos verdade-avaliacao
desenvolvimento ablacoes certificados-raiz mecanismo triagem-apoio apoio apoio-orfaos fronteira"
for c in $CAMPAIGNS; do
  [ -f "$SRC/results/campaigns/$c/campaign.json" ] || { log "FAIL campaign $c not found"; exit 1; }
done

# 1. Code: the tree of main, as committed.
git -C "$WT" read-tree -u --reset "$(git rev-parse main)"
# 2. Branch files: README of the article and the .gitignore that tracks the data.
cp "$SRC/docs/ecml_mlj_2027/README.md" "$WT/README.md"
cp "$SRC/docs/ecml_mlj_2027/gitignore" "$WT/.gitignore"
rm -f "$WT/REPRODUCING.md"
SEED_T=$(python3 -c "import json;print(json.load(open('$SRC/results/campaigns/pools-arvores/campaign.json'))['semente_ordem'])")
sed -i "s/{{seed}}/$SEED_T/" "$WT/README.md"
# 3. Data: pools (no synthetic pool is stored) and the records of the article.
mkdir -p "$WT/data/pools" "$WT/results/campaigns"
for k in "$SRC"/data/pools/*; do
  [ "$(basename "$k")" = "sintetico" ] && continue
  rsync -a --delete "$k" "$WT/data/pools/"
done
for c in $CAMPAIGNS; do
  rsync -a --delete --exclude claims/ --exclude instances/ --exclude certificates/ --exclude solver_logs/ \
    "$SRC/results/campaigns/$c" "$WT/results/campaigns/"
done
for d in avaliacao apoio desenvolvimento pilot fronteira; do
  [ -d "$SRC/results/$d" ] && rsync -a --delete "$SRC/results/$d" "$WT/results/"
done
# 4. Checks: what git will track, the largest files and the total size.
git -C "$WT" add -A
(cd "$WT" && git ls-files -z | python3 -c "
import os, sys
files = [f for f in sys.stdin.read().split(chr(0)) if f and os.path.isfile(f)]
sizes = sorted(((os.path.getsize(f), f) for f in files), reverse=True)
total = sum(s for s, _ in sizes)
print(f'[paper-branch] tracked files: {len(files)}; total {total / 1e6:.0f} MB; largest:')
for s, f in sizes[:5]:
    print(f'  {s / 1e6:7.1f} MB  {f}')
big = [f for s, f in sizes if s > 50_000_000]
if big:
    print('[paper-branch] WARNING files above 50 MB:', big)
")
log "pools-plan order seed: $SEED_T"
(cd "$WT" && python3 tools/repo_check.py --stage repo)
log "ready; review with 'git -C $WT status --short | head' and commit"
