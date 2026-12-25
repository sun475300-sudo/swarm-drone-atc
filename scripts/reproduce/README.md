# 벤치마크 재현 스크립트

보장 범위와 환경 설정은 [docs/REPRODUCIBILITY.md](../../docs/REPRODUCIBILITY.md)에 있습니다.

| 파일 | 하는 일 |
|---|---|
| `run_one.sh <scenario> <method> <seed>` | 한 번 실행해 `results/<scenario>/<method>/seed<N>.json` 저장 |
| `run_all.sh` | 표준 시나리오 7종 × `vo`·`sdacs_hybrid` × 시드 0~29 (420회) 실행 후 집계 |
| `aggregate.py --root results` | 저장된 결과를 `results/summary.parquet`으로 모음 (`--csv`로 CSV 저장) |
| `verify_canonical_hashes.py` | 기준 항목 3개를 다시 실행해 `config/canonical_hashes.yaml`과 비교 |
| `make_lock.sh` | `requirements.txt`에서 `requirements.lock.txt` 재생성 |
| `set_seed.py <seed> [-- 명령]` | `src.utils.rng.set_global_seed`를 적용하고 명령 실행 |

```bash
bash scripts/reproduce/run_one.sh 02_dense_intersection sdacs_hybrid 42
METHODS=sdacs_hybrid SEEDS="0 1 2" bash scripts/reproduce/run_all.sh
```

`orca`는 `rvo2`를 따로 설치해야 하고 `cbs`는 아직 구현되지 않았습니다.
[비교 방법의 구현 상태](../../benchmarks/baselines/README.md)를 참고하세요.
