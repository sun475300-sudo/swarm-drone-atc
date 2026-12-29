# SDACS 문서 안내

[프로젝트 소개](../README.md) · [공개 사이트](https://sun475300-sudo.github.io/swarm-drone-atc/) · [사용자 매뉴얼](user_manual.md) · [실행 점검 보고서](validation/run-report.md)

## 처음 실행할 때

| 해 볼 일 | 시작 위치 | 확인할 내용 |
|---|---|---|
| 두 팀의 일정을 조정하기 | [신호등 체험](https://sun475300-sudo.github.io/swarm-drone-atc/sky-signal.html?lang=ko) · [예약 비교 예제](../README.md#예약-비교-예제) | 촬영을 미루면 구역 중복은 사라지지만 마감은 10분 늦어집니다. |
| 비행 장면을 살펴보기 | [3D 데모](https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html) · [로컬 실행](../README.md#로컬-웹-실행) | **경로 충돌 (100대)**에서 일시정지한 뒤 기체 상태와 이벤트를 대조합니다. |
| 같은 조건으로 수치를 비교하기 | [Python 설치와 실행](../README.md#python-빠른-시작) · [결과 읽기](user_manual.md#결과-읽기) | 시드 42로 20대와 50대를 각각 60초간 모의 비행합니다. 두 JSON 파일의 이륙 수와 위험 기록을 비교합니다. |

브라우저와 Python은 기본적으로 따로 실행됩니다. Python의 [경로 충돌 시나리오](../config/scenario_params/route_conflict.yaml)는 48대가 24쌍으로 만나는 조건입니다. 브라우저 데모의 100대와 조건이 다릅니다.

## 결과를 검토할 때

| 목적 | 읽는 순서 |
|---|---|
| 일정 10건의 중복 확인 | [예제와 명령](validation/README.md) → [입력 일정](validation/sample-schedule.csv) → [45쌍의 합성 기준표](validation/sample-reference.csv) |
| 모의 비행 결과 해석 | [점검 보고서](validation/run-report.md) → [시나리오별 설정](../config/scenario_params/) → [결과 재현](REPRODUCIBILITY.md) |
| 회피 방법 비교 | [벤치마크](../benchmarks/README.md) → [방법별 구현 범위](../benchmarks/baselines/README.md) → [재현 스크립트](../scripts/reproduce/README.md) |
| 현장 실증 준비 | [실증 절차와 중단 기준](validation/field-trial.md) → [빈 시험 일지](validation/trial-log.csv) |
| 실기체 연동 검토 | [MAVLink 규격](MAVLINK_SPEC.md) → [하드웨어 연동 시험 점검표](HITL_CHECKLIST.md) |

**모의 비행 결과만으로 실제 운항의 안전성을 판단할 수 없습니다.** 보고서 수치를 인용할 때는 기체 수, 모의 시간, 시드, 반복 횟수를 함께 적으세요.

## 개발하거나 발표할 때

| 찾는 내용 | 문서 |
|---|---|
| 관제 구조와 회피 방식 | [시스템 구조](architecture.md) · [APF 수렴](APF_CONVERGENCE_PROOF.md) · [CBS 완전성과 최적성](CBS_COMPLETENESS_OPTIMALITY.md) · [GPU 비교](gpu_benchmark_report.md) |
| 화면과 데이터 연결 | [대시보드와 웹 API](user_manual.md#대시보드와-웹-api) · [React 관리 화면](../frontend/README.md) · [콘솔 API](SDACS_API.md) · [전송 규격](schemas/telemetry.schema.json) · [해양 탐지 모델](maritime_detection_technical.md) |
| 빌드와 배포 | [데스크톱 빌드](../README.md#데스크톱-빌드) · [배포 안내](RELEASE_GUIDE.md) · [Docker](../docker/README.md) |
| 발표와 보고 | [보고서 모음](report/) · [발표 자료와 수치 정정 안내](presentation/README.md) |
| 연구 자료 검토 | [논문 초안과 재검증 항목](paper/README.md) · [특허 준비 자료](patent/README.md) |

발표 자료에는 제작 당시 수치가 남아 있습니다. 재사용 전에 [수정할 수치](presentation/README.md#바꿔야-할-수치)를 확인하세요. 논문 초안의 비교 결과는 [방법별 구현 범위](../benchmarks/baselines/README.md)를 확인한 뒤 해석하세요.

## 공개 경로 관리

`docs/`의 파일은 공개 사이트에 그대로 올라갑니다. 실제 일정표와 개인 정보가 담긴 시험 일지는 저장소 밖에 보관하세요.
[드론](simulator.html)과 [해양](maritime_detection_simulator.html) 시뮬레이터 원본을 수정한 뒤에는 저장소 루트에서 `python scripts/serve.py`로 확인하세요.
