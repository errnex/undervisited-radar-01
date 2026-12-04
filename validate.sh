#!/usr/bin/env bash
# Reproduce the validation in VALIDATION.md.
# Requires the competition kit (examples/ + checker) at $KIT, defaulting to the
# unpacked kit next to this repository's parent folder layout used at build time.
#   KIT=/path/to/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit ./validate.sh
set -u
KIT="${KIT:-$HOME/workspace/makefun/undervisited-radar-kit/u-janzen-madsen-2-undervisited-radar-rank-the-next-3384a9d4-kit}"
MAIN="$(cd "$(dirname "$0")" && pwd)/main.py"
CHECKER="$KIT/examples/reference/checker/pack/main.ts"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
points=0
passes=0
echo "case  runtime  sha256(first 12)  checker"
for c in ex1 p01 p02 p03 p04 p05 p06 p07 p08 p09 p10 p11 p12; do
  t0=$(date +%s%N)
  python3 "$MAIN" "$KIT/examples/input/$c.in" "$TMP/$c.out"
  t1=$(date +%s%N)
  ms=$(( (t1 - t0) / 1000000 ))
  python3 "$MAIN" "$KIT/examples/input/$c.in" "$TMP/$c.2.out"
  s1=$(sha256sum "$TMP/$c.out" | cut -c1-12)
  s2=$(sha256sum "$TMP/$c.2.out" | cut -c1-12)
  if [ "$s1" != "$s2" ]; then echo "$c NON-DETERMINISTIC"; exit 1; fi
  line=$(node "$CHECKER" "$KIT/examples/input/$c.in" "$KIT/examples/reference/$c.out" "$TMP/$c.out")
  echo "$c  ${ms}ms  $s1  $line"
  case "$line" in *": pass"*) passes=$((passes+1)); if [ "$c" = ex1 ]; then points=$((points+4)); else points=$((points+8)); fi;; esac
done
echo "passes: $passes/13  dev points: $points/100 (ex1 4 pts, p-cases 8 pts each)"
