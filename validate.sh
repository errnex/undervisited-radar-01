#!/bin/sh
# Validate main.py on all 13 dev cases through the official checker.
# Usage: ./validate.sh
# Prints one line per case (score, bar, pass/fail) and a totals line.
set -u
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
KIT="$HOME/workspace/makefun/undervisited-radar-kit/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit"
OUTDIR="/tmp/undervisited-radar-out"
mkdir -p "$OUTDIR"
CHECKER="$KIT/examples/reference/checker/pack/main.ts"
total=0
passes=0
for id in ex1 p01 p02 p03 p04 p05 p06 p07 p08 p09 p10 p11 p12; do
  start=$(date +%s%N)
  python3 "$DIR/main.py" "$KIT/examples/input/$id.in" "$OUTDIR/$id.out"
  end=$(date +%s%N)
  ms=$(( (end - start) / 1000000 ))
  result=$(node "$CHECKER" "$KIT/examples/input/$id.in" "$KIT/examples/reference/$id.out" "$OUTDIR/$id.out")
  status=$?
  if [ "$id" = "ex1" ]; then pts=4; else pts=8; fi
  if [ $status -eq 0 ]; then
    total=$((total + pts)); passes=$((passes + 1)); verdict=PASS
  else
    verdict=FAIL
  fi
  echo "$id: $result ($verdict, ${ms}ms) picks=$(cat "$OUTDIR/$id.out")"
done
echo "TOTAL: $total/100 points, $passes/13 passes"
