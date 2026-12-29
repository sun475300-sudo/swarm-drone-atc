# 결과 재현

비교할 때는 코드 버전, 패키지 버전, 입력 조건과 시드를 같게 맞추세요. 실행 시간과 메모리 사용량은 달라질 수 있습니다.

[실행 점검 보고서](validation/run-report.md)는 Python 관제 엔진의 측정값을 담고 있습니다. [벤치마크](#벤치마크)에서는 별도 시나리오와 [간소화한 비교 모델](../benchmarks/baselines/README.md)을 사용합니다.

## 모의 비행

먼저 [사용자 매뉴얼](user_manual.md#설치)에 따라 가상 환경을 준비하세요. 아래 명령은 저장소 루트에서 실행합니다. 같은 이름의 JSON을 보관하려면 출력 폴더를 바꾸세요.

| 대조할 표 | 조건 | 비교 방법 |
|---|---|---|
| [60초 단일 실행](../README.md#60초-실행-결과-읽기) | 20대·50대, 시드 42 | 각 JSON 파일의 이륙·위험·근접·모의 충돌·완료 구간 수와 경로 효율을 대조 |
| 600초 수정 전후 | 20대·50대·100대, 시드 42·7·13·1·2 | 기체 수별로 시드 5개의 측정값을 평균한 뒤 버전별로 비교 |
| 시나리오 | 시나리오 파일의 기본 시간, 기본 시드 42, 3회 | 실행 순서대로 세 값을 각각 대조 |

**60초 단일 실행**

```sh
python main.py simulate --drones 20 --duration 60 --seed 42 --output results/run20.json
python main.py simulate --drones 50 --duration 60 --seed 42 --output results/run50.json
```

**600초 반복 실행**

Bash에서 다음 명령을 실행하면 현재 버전의 결과 파일 15개가 생성됩니다. 예를 들어 100대의 모의 충돌 평균은 `run100-*.json` 파일 5개의 `collision_count`를 더해 5로 나눈 값입니다.

```bash
for count in 20 50 100; do
  for seed in 42 7 13 1 2; do
    python main.py simulate --drones "$count" --duration 600 --seed "$seed" \
      --output "results/run${count}-${seed}.json"
  done
done
```

수정 전 수치를 비교하려면 [수정 전 버전](https://github.com/sun475300-sudo/swarm-drone-atc/tree/ea22448cfea4354df365bc119278eb62032c5069)에서도 같은 조건으로 실행해 결과를 따로 보관하세요.
이 명령의 범위는 기본 바람 조건까지입니다. 보고서의 풍속 12 m/s 조건과 200대 시험은 별도 실험입니다.

**경로 충돌 시나리오**

```sh
python main.py scenario route_conflict --runs 3 --seed 42
```

`simulate`는 지정한 시드를 그대로 사용합니다. [시나리오 실행기](../simulation/scenario_runner.py)는 기본 시드로 `numpy.random.default_rng`를 초기화하고 실행마다 새 시드를 뽑습니다. 두 명령에 42를 지정해도 각 실행에서 사용하는 난수는 달라집니다.

## 벤치마크

| 방법 | 명령 |
|---|---|
| Docker | `docker compose -f docker/docker-compose.reproducible.yml run --rm sdacs-repro` |
| 로컬 | Python 3.11 가상환경에서 `python -m pip install -r requirements.lock.txt`와 아래 환경 변수 설정 후 `bash scripts/reproduce/run_all.sh` |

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
비교하므로 CPU나 라이브러리 버전에 따른 마지막 자리 차이는 무시합니다. [CI](../.github/workflows/ci.yml)의 `reproducibility` 작업도 같은 검사를 합니다.

결과가 달라지는 수정을 의도했다면 해당 항목의 `status`를 `pending`으로 바꾸고 `--capture`를 붙여 새 해시를 기록합니다.

## 패키지 갱신

`requirements.txt`를 고친 뒤 `bash scripts/reproduce/make_lock.sh`로 `requirements.lock.txt`를 다시 만들고 함께 커밋합니다.
