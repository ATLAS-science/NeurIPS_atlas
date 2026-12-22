#!/bin/sh
# Check and build every workshop of this repository (one folder each), several at the same time.
# Run:  sh tools/build_workshops.sh
set -e
cd "$(dirname "$0")/.."
LOGS=$(mktemp -d); export LOGS
ls -d */data/atlas.yaml | cut -d/ -f1 |
  xargs -P "$(nproc)" -I{} sh -c 'ATLAS_SUB={} python3 tools/check_atlas.py > "$LOGS/{}.log" 2>&1 && ATLAS_SUB={} python3 tools/build_atlas.py >> "$LOGS/{}.log" 2>&1 || { echo "{} failed"; cat "$LOGS/{}.log"; exit 1; }'
echo "all workshops built"
