# 결과 재현

같은 코드, 같은 설정, 같은 시드는 같은 결과를 냅니다. 무작위 값은 모두 `numpy.random.default_rng(seed)`에서 나오고
실제 시각을 계산에 쓰지 않습니다. 실행 시간과 메모리 사용량은 매번 다릅니다.

## 모의 비행

```sh
python main.py simulate --drones 50 --duration 600 --seed 42 --output results/run.json
python main.py scenario route_conflict --runs 3 --seed 42
```

[실행 점검 보고서](validation/run-report.md)의 수치는 이 명령으로 다시 얻을 수 있습니다.

## 벤치마크

| 방법 | 명령 |
|---|---|
| Docker | `docker compose -f docker/docker-compose.reproducible.yml run --rm sdacs-repro` |
| 로컬 | Python 3.11 가상환경에서 `pip install -r requirements.lock.txt` 후 `bash scripts/reproduce/run_all.sh` |

두 방법 모두 표준 시나리오 7종 × 방법 2종 × 시드 30개, 총 420회를 실행하고 `results/summary.parquet`으로 모읍니다.
한 항목만 실행하는 방법은 [스크립트 설명](../scripts/reproduce/README.md)에 있습니다.

로컬에서 실행할 때는 컨테이너와 같은 환경 변수를 설정합니다.

```sh
export PYTHONHASHSEED=0 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
```

## 결과가 바뀌었는지 확인하기

```sh
python scripts/reproduce/verify_canonical_hashes.py
```

[기준 항목 3개](../config/canonical_hashes.yaml)를 다시 실행해 저장된 해시와 비교합니다. 실행 시간 항목을 빼고 유효숫자 9자리까지
비교하므로 CPU나 라이브러리 버전에 따른 마지막 자리 차이는 무시합니다. CI가 변경마다 같은 검사를 합니다.

결과가 달라지는 수정을 의도했다면 해당 항목의 `status`를 `pending`으로 바꾸고 `--capture`를 붙여 새 해시를 기록합니다.

## 패키지 갱신

`requirements.txt`를 고친 뒤 `bash scripts/reproduce/make_lock.sh`로 `requirements.lock.txt`를 다시 만들고 함께 커밋합니다.
