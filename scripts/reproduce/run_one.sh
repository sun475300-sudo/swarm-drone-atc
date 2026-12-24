#!/usr/bin/env bash
# 벤치마크 한 칸을 실행해 results/<scenario>/<method>/seed<N>.json에 저장한다.
#
# 사용법: scripts/reproduce/run_one.sh <scenario> <method> <seed>
# 예:     scripts/reproduce/run_one.sh 01_corridor_crossing sdacs_hybrid 42

set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../.."

SCENARIO="${1:?scenario가 필요합니다 (benchmarks/scenarios/ 참고)}"
METHOD="${2:?method가 필요합니다 (orca, vo, cbs, sdacs_hybrid)}"
SEED="${3:-0}"

python main.py benchmark --scenario "$SCENARIO" --method "$METHOD" --seed "$SEED" \
  --output "results/${SCENARIO}/${METHOD}/seed${SEED}.json"
