#!/usr/bin/env bash
# 표준 시나리오 7종 × 방법 2종 × 시드 30개 = 420회 실행 후 results/summary.parquet으로 모은다.
#
# 다른 조합은 환경 변수로 지정한다.
#   METHODS="orca vo cbs sdacs_hybrid" SEEDS="0 1 2" bash scripts/reproduce/run_all.sh

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

SCENARIOS=(benchmarks/scenarios/0[1-7]_*/)
read -r -a METHODS <<< "${METHODS:-orca sdacs_hybrid}"
read -r -a SEEDS <<< "${SEEDS:-$(seq -s ' ' 0 29)}"

TOTAL=$(( ${#SCENARIOS[@]} * ${#METHODS[@]} * ${#SEEDS[@]} ))
DONE=0
FAILED=0

for path in "${SCENARIOS[@]}"; do
  scenario="$(basename "$path")"
  for method in "${METHODS[@]}"; do
    for seed in "${SEEDS[@]}"; do
      DONE=$(( DONE + 1 ))
      printf "[%d/%d] " "$DONE" "$TOTAL"
      bash scripts/reproduce/run_one.sh "$scenario" "$method" "$seed" || FAILED=$(( FAILED + 1 ))
    done
  done
done

python scripts/reproduce/aggregate.py --root results --out results/summary.parquet
if (( FAILED > 0 )); then
  echo "[fail] $FAILED/$TOTAL runs failed" >&2
  exit 1
fi
