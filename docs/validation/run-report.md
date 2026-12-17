# SDACS 실행 점검과 수정 내역

**2026-12-16 · 로컬 소프트웨어 검증**. Windows, Python 3.12.10, CPU 환경, Chromium으로 확인했습니다. 첫 점검의 비교 기준은 [정리 전 커밋 0f718ec0](https://github.com/sun475300-sudo/swarm-drone-atc/commit/0f718ec0d70650dc811c8d8bd0f834c117ef8f76)입니다. 실제 비행, 통신 거리, 현장 안전성은 시험하지 않았습니다.

[검증 자료 순서](README.md) · [실증 준비와 중단 기준](field-trial.md) · [파일 이동표](../repository/moved.md) · [저장소 검사 기록](https://github.com/sun475300-sudo/swarm-drone-atc/actions)

## 01 · 재현한 문제와 적용한 수정

| 번호 | 증상과 재현 조건 | 수정 및 확인 방법 |
|---:|---|---|
| 01 | 09:20에 끝나고 09:20에 시작하는 두 예약이 경계에서 동시에 활성으로 표시됐습니다. | 시작만 포함하고 끝은 제외합니다. 같은 시각에 만료 정리도 이뤄집니다. [시간 경계 시험](../../tests/test_reservation_slots.py) |
| 02 | 예약표가 가득 차면 새 신청이 기존의 유효한 예약을 밀어냈습니다. 잘못된 시간·고도 구간도 들어갈 수 있었습니다. | 유효한 구간을 먼저 확인하고 취소 또는 정당한 우선순위 교체에 사용할 자리만 재사용합니다. [예약 모델](../../simulation/airspace_reservation.py) |
| 03 | 신청을 순차 등록하면서 거절된 건을 버리면 그 건이 다른 요청과도 겹쳤다는 사실을 놓칩니다. | 전체 쌍을 독립적으로 비교합니다. 10건 예제에서 45쌍을 확인하고 오경보와 누락을 구별합니다. [회귀 시험](../../tests/test_schedule_review.py) |
| 04 | Python에 연결하기 전에도 브라우저가 자체 기체 50대를 표시하고 소켓 연결만으로 갱신 중처럼 보였습니다. | 첫 유효 프레임 전에는 0대와 WAIT를 표시합니다. 이후 SIM LIVE, STALE, OFFLINE을 구분하며 로컬 조작을 차단합니다. [브리지 시험](../../tests/e2e/bridge_snapshot.mjs) |
| 05 | Python의 `DR000`과 브라우저 자체 번호가 달랐고 북쪽 좌표와 고도가 뒤바뀌었습니다. | ID로 대응하고 Python의 동·북·고도를 화면의 X·Z·Y에 매핑합니다. 기체 순서가 바뀌어도 선택을 유지합니다. [3D 원본](../../swarm_3d_simulator.html) |
| 06 | 잘못된 좌표·중복 ID·역순 프레임이 들어오거나 옆 시뮬레이터가 멈춘 뒤에도 최신 데이터처럼 보일 수 있었습니다. | 프레임 전체를 검증합니다. 새 유효 프레임이 5초간 없으면 마지막 주 화면을 유지하고 이웃 표식을 숨깁니다. 복귀와 연결 해제도 검사합니다. [두 인스턴스 시험](../../tests/e2e/federation_two_instance.mjs) |
| 07 | 실제 이벤트 집계와 다른 객체를 읽어 근접 경고 등의 누적값이 0으로 나갔습니다. | [통계 모듈](../../simulation/analytics.py)에서 집계한 값을 전송합니다. 유효하지 않은 수치는 해당 프레임만 건너뛰고 구독자가 없으면 직렬화하지 않습니다. [전송 시험](../../tests/test_ws_bridge.py) |
| 08 | 소스 문자열이 다른 함수로 옮겨졌다는 이유만으로 스키마 시험이 실패했습니다. | 직렬화한 실제 패킷을 파싱해 필수 키와 예상 수치를 대조합니다. [스키마](../schemas/telemetry.schema.json) · [시험](../../tests/test_telemetry_schema.py) |
| 09 | 상태 목록에서 최우선 순위 0을 누락값으로 취급했습니다. 30행 표시에 전체 기체 정렬과 중복 DOM 갱신이 필요했습니다. | 상태별로 최대 30개만 담아 입력 순서를 유지하고 한 번에 렌더링합니다. [선택 결과 대조](../../tests/e2e/fleet_preview.mjs) |
| 10 | 같은 장면의 관제 표식이 상단 13대, 범례 9대, 실제 장면 21개로 달랐습니다. 특정 GPU 제품명도 고정돼 있었습니다. | 브라우저 장면의 배열에서 두 숫자를 가져옵니다. Python 화면에서는 해당 데모 표식을 숨기고 렌더링 방식은 WebGL로 표시합니다. |
| 11 | 별도 FastAPI 대시보드에서 좌표 누락이 원점으로 처리되거나 잘못된 형식이 구독을 끊었습니다. 데모가 외부 입력을 덮어썼습니다. | 완전한 로컬 좌표를 검증하고 첫 유효 제출 후에는 데모를 중단합니다. 데이터 출처와 API 마지막 수신 후 경과 시간을 분리합니다. [API 시험](../../tests/test_api_server_smoke.py) · [화면 시험](../../frontend/src/api.test.js) |
| 12 | 첫 방문 언어가 항상 한국어였고 과거 보고서의 수치가 현재 결과처럼 보였습니다. 이전 사이트맵 일부 주소도 실제 파일과 달랐습니다. | 한·영 화면과 일정 바로가기를 연결하고 수치별 시험 조건을 표시합니다. [화면 시험](../../tests/e2e/sky_signal.mjs)과 [이전 주소 검증](../../tests/test_repository_navigation.py)을 추가했습니다. |
| 13 | 서비스 워커가 오래된 HTML을 우선했고 활성화 때 같은 호스트의 다른 프로젝트 캐시도 삭제했습니다. | 온라인에서 정적 파일을 재검증하고 오프라인에서만 저장본을 엽니다. SDACS 캐시만 정리합니다. [재방문·오프라인 시험](../../tests/e2e/offline_cache.mjs) |

### 추가 점검 · [d6fa1005](https://github.com/sun475300-sudo/swarm-drone-atc/commit/d6fa100555907b9578cb533c0e7f70915b0df41d) 이후

| 번호 | 재현한 문제 | 수정 후 확인 |
|---:|---|---|
| 14 | 50대·60초 시험에서 29건 승인, 21건 거절 후에도 50대가 이륙했습니다. | [요청과 응답](../../simulation/drone_agent.py)의 시각·송신자를 대조하고 재요청을 구별합니다. 이번 6회 시험에서 유효 승인 없이 이륙한 기록은 0건입니다. |
| 15 | 상세 기록 한도 5만 건을 넘으면 누적 통계도 멈췄습니다. 출력 시점에 따라 마지막 구간이 빠졌습니다. | [이벤트 계수](../../simulation/analytics.py)와 보관 목록을 분리하고, 종료 시 누적 거리와 비행 시간을 기체별 합계와 대조했습니다. 충전해도 과거 사용량을 유지합니다. |
| 16 | 완료 구간이 없어도 경로 효율이 100%로 보였고, 측정값이 없는 기준도 통과할 수 있었습니다. | [회귀 시험](../../tests/test_analytics.py)에서 미측정을 JSON `null`과 빈 CSV 값으로 확인합니다. 미측정만 남으면 `incomplete`, 한 항목이라도 실패하면 `failed`로 판정합니다. |
| 17 | 반복 실험의 면적 설정이 실제 좌표 범위에 반영되지 않았습니다. | 같은 시드로 25 km²와 100 km²의 좌표 범위와 결과를 [비교](../../tests/test_monte_carlo.py)했습니다. |
| 18 | 배포용 파일을 Git에서 중복 관리했고 저장소 밖에 빌드하면 경로 출력 중 오류가 났습니다. | [파일 이동표](../repository/moved.md)와 [재생성 시험](../../tests/test_repository_navigation.py)을 추가했습니다. 공개 페이지 원본과 저장소 밖의 빌드 결과를 모두 대조합니다. |
| 19 | 기존 빌드 도구는 Electron 39를 사용했습니다. | Electron 45.7.0으로 [고정](../../package.json)했습니다. [빌드 검사](../../.github/workflows/desktop-build.yml)는 Windows 앱·포터블 실행, Linux AppImage 내부 파일, macOS DMG 무결성을 확인합니다. 기존 릴리스 파일은 그대로입니다. |
| 20 | 좌표에 NaN이 섞이거나 우선순위가 문자열이면 뒤의 정상 요청도 처리되지 않았습니다. | [요청 검사](../../tests/test_airspace_controller.py)에서 잘못된 자료는 대기열에 넣기 전에 `CLEARANCE_INVALID`로 집계합니다. 정상 요청은 계속 처리합니다. |
| 21 | 발표용 실행기가 8050번을 쓰던 다른 앱을 강제로 종료하도록 작성돼 있었습니다. | [실행기](../../scripts/launch_demo.ps1)가 빈 포트를 선택합니다. 8050번을 점유한 채 `-CheckOnly`를 실행해 8051번에서 HTTP 200을 확인했고, 기존 수신 소켓은 유지됐습니다. |
| 22 | 50대·600초·시드 7에서 실행 프로세스에 따라 완료 구간이 26개 또는 27개로 달라졌습니다. | 같은 비용의 [경로 후보](../../simulation/cbs_planner/cbs.py)는 생성 순서로 비교합니다. Python의 프로세스별 해시 대신 [공통 식별자 계산](../../simulation/apf_engine/apf.py)을 사용합니다. [동률 시험](../../tests/test_cbs.py) · [해시 독립성 시험](../../tests/test_apf.py) |

## 02 · 계측 결과와 한계

| 조건 | 이전 | 변경 후 |
|---|---:|---:|
| 합성 상태 10,000개에서 상위 30개 선택 | 전체 안정 정렬 1.452 ms | 상태별 제한 선택 0.193 ms |

Node.js v24.24.0에서 각 방식 20회 실행 평균을 한 표본으로 잡고 준비 2회 후 11개 표본의 중앙값을 사용했습니다. 마지막 한 항목에 최고 우선순위를 둔 입력을 포함해 9개 입력의 결과 순서를 대조했습니다. 비교 대상은 우선순위 0을 올바르게 처리하는 전체 정렬입니다. **목록 선택 시간만 측정**했으므로 3D 렌더링이나 전체 시뮬레이션의 속도 개선 비율로 환산할 수 없습니다.

```sh
node tests/e2e/fleet_preview.mjs --benchmark
python main.py simulate --duration 60 --drones 20 --seed 42 --output results/run20.json
python main.py simulate --duration 60 --drones 50 --seed 42 --output results/run50.json
```

| 60초 · 시드 42 · 조건별 1회 | 승인 후 이륙 | 잠재 충돌 기록 | 근접 경고 | 모의 충돌 기록 | 완료 구간 | 경로 효율 |
|---|---:|---:|---:|---:|---:|---:|
| 20대 | 20 | 22 | 0 | 0 | 0 | `null` |
| 50대 | 48 | 136 | 1 | 2 | 0 | `null` |

50대 시험에서 2대는 종료까지 지상에 남았습니다. 거절 후 재신청할 수 있으므로 요청 건수와 기체 수는 다릅니다. 완료 구간이 없으면 경로 효율을 산출하지 않습니다. [이전 자동 시험](https://github.com/sun475300-sudo/swarm-drone-atc/actions/runs/49646083263/job/152911003779)에서는 20대·50대의 잠재 충돌 기록이 각각 49건·229건이었습니다. 승인 처리와 집계 방식이 바뀌어 전후 수치를 성능 개선율로 환산할 수 없습니다.

### 모의 시간 600초로 늘려 재확인

`python main.py simulate --duration 600 --drones 50 --seed 42`를 실행하고 `--seed`를 7과 13으로 바꿔 반복합니다. 같은 기체가 다음 구간에 다시 출발할 수 있습니다.

| 시드 | 이륙한 고유 기체 | 총 이륙 | 잠재 충돌 기록 | 근접 경고 | 모의 충돌 기록 | 완료 구간 |
|---:|---:|---:|---:|---:|---:|---:|
| 42 | 50 | 73 | 380 | 6 | 6 | 27 |
| 7 | 50 | 73 | 429 | 7 | 2 | 27 |
| 13 | 50 | 75 | 957 | 198 | 7 | 27 |

한 기체 쌍의 같은 상황이 여러 시점에 기록될 수 있습니다. 특히 시드 13의 경고 198건을 독립적인 사건 198개로 해석하면 안 됩니다. 세 시험 모두 모의 충돌 기록이 남았습니다. 소프트웨어 시험 통과는 모의 충돌이 없었다는 뜻이 아니며 이 수치로 실제 비행의 안전성이나 처리량을 입증할 수 없습니다.

시드 7의 50대·600초 실험을 별도 Python 프로세스 6개에서 다시 실행했습니다. `PYTHONHASHSEED`를 0부터 5까지 바꿔도 6회 모두 완료 구간 27개, 이륙 73회였고 임의로 생성되는 식별자를 제외한 692개 이벤트의 순서와 값이 일치했습니다. 이 비교는 동일한 CPU 환경에 한정됩니다.

추가로 8대·시드 7·800초에서 9개 구간이 완료됐습니다. 총 6회 모두 이륙별 승인 키를 한 번씩 대조하고 각 기체의 누적 거리 및 비행 시간 합계가 최종 집계와 일치하는지 검사했습니다.

## 03 · 실행한 검사

| 범위 | 결과 |
|---|---|
| pytest 전체 + Python Playwright + 커버리지 | **9,705 통과, 14 건너뜀, 실패 0, 경고 2**, `src`와 `simulation` 합산 **87.86%** |
| React 관리 화면·코어 패키지 | Vitest 7건, 코어 패키지 8건 통과. Vite 프로덕션 빌드 성공 |
| 브라우저 | 3D·해양 스모크, 오프라인 재방문, 브리지 상태 변화, 두 인스턴스 4대·6대, 3가지 일정과 두 언어별 90개 조합 통과 |
| 형식·문서 | CI 범위 Ruff, mypy 61개 소스, 브라우저 API 414개 실측 대조, 시뮬레이터 배포 사본 확인 |
| 디렉터리 정리 | 루트의 추적 파일 33개 중 7개를 이동해 26개 유지. 중복 사본 8개와 재생성 가능한 시작 페이지 1개 제거. [파일 목록](../repository/README.md) 2,238개 경로 및 Pages 이전 주소 23개 대조 |
| Windows | Electron 45.7.0, NSIS 설치 프로그램과 포터블 패키지 생성. 설치 전 패키지에서 3D 렌더링·시간 진행·화면 전환 확인. 포터블 실행 시 앱 프로세스 시작 확인 |

건너뛴 14건은 CPU 환경의 CUDA 4건, 선택 패키지 4건, Linux AppImage 2건, Windows에서의 Unix 권한 1건, 테스트 전제조건 미충족 3건입니다. 경고는 Starlette 테스트 클라이언트와 pytest 클래스 픽스처의 향후 변경 안내입니다. 다른 반복 실험을 동시에 실행했을 때 메모리가 부족해 브라우저 준비 단계에서 7개 검사가 시간 초과됐습니다. 같은 시간 제한을 유지한 채 해당 7개와 전체 검사를 순차 재실행했습니다. 표는 최종 전체 실행 결과입니다.

## 04 · 재실행 순서

저장소 루트에서 [개발 환경](../../README.md#개발과-검증)을 준비합니다. 전체 브라우저 시험에는 Python Playwright와 Chromium도 설치합니다.

```sh
python -m pip install -e ".[dev]" playwright
python -m playwright install chromium
# 로컬 재검증에서는 OPENBLAS_NUM_THREADS, OMP_NUM_THREADS, MKL_NUM_THREADS,
# NUMEXPR_NUM_THREADS를 각각 1로 지정했습니다.
python -m pytest tests/ -o addopts="" -n 4 --dist loadfile --tb=short -q -ra --cov=src --cov=simulation --cov-fail-under=80
python scripts/build_simulator.py --check --sync-only
python scripts/build_simulator.py
python scripts/build_simulator.py --check
python scripts/extract_sdacs_api.py --check
python scripts/repository_index.py --check
python scripts/prepare_pages.py
```

루트에서 `npm install`과 `npm run pw:install`을 실행합니다. `python scripts/serve.py --no-browser --port 8123`으로 로컬 서버를 열고 다른 터미널에서 다음을 실행합니다.

```sh
npm run smoke:site
npm run smoke:offline
npm run smoke:bridge
npm run smoke:federation
npm run smoke:fleet
npm run smoke:maritime
npm run smoke
npm --prefix frontend ci
npm --prefix frontend test
npm --prefix frontend run build
```

포트가 다르면 `SDACS_SITE_URL`은 소개 페이지가 있는 주소(마지막 `/docs/` 포함), `SIM_URL`은 3D 원본의 전체 주소로 설정합니다. 외부 입력과 화면 표시는 소프트웨어의 상태만 의미합니다. 현장 단계는 [실증 절차](field-trial.md)를 따로 검토합니다.
