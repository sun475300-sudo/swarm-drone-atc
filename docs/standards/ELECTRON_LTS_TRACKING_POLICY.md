# Electron LTS 추적 정책 (ODYSSEY Phase 484)

> 10년 지속 가능성(Continuum 트랙). 데스크탑 앱이 의존하는 Electron 런타임이
> *언제 보안 지원 창을 벗어나는가* 를 결정적 정책으로 명문화한다. 본 문서는
> 규칙을 **서술**할 뿐, 유일한 실행 가능 명세는
> `simulation/electron_lts_policy.py` 다(중복 로직 없음 — 테스트가 일치 강제).

## 위치

- 정책 엔진: [`simulation/electron_lts_policy.py`](../../simulation/electron_lts_policy.py)
- 테스트: [`tests/test_electron_lts_policy.py`](../../tests/test_electron_lts_policy.py)
- 핀 출처: [`package.json`](../../package.json) (`devDependencies.electron`)
- 자매 정책: [`simulation/dependency_gate.py`](../../simulation/dependency_gate.py) (Phase 481 — 의존성 자동 머지)

## 배경 — Electron 지원 정책

Electron 은 상류 공시상 **최신 3개 stable major** 에만 보안 패치를 백포트하며,
약 **8주** 주기로 새 major 를 출시한다(Chromium 케이던스 정렬). 즉 핀이 최신
대비 3 major 이상 뒤처지면 *보안 백포트가 끊긴* 런타임으로 배포된다.

## 자문이지 집행 아님

본 정책은 업그레이드를 **권고**할 뿐, 핀을 실제로 올리거나 빌드를 막지
않는다(부수효과 0). 사람/CI 가 결정을 집행한다. 같은 입력은 항상 같은 결정을
낸다(무작위성 0).

## 입력

| 필드 | 의미 |
|---|---|
| `pinned_major` | 리포가 고정한 Electron major (`package.json` 핀에서 파싱) |
| `latest_stable_major` | 상류 최신 stable major (수동 스냅샷 상수) |

`lag = latest_stable_major − pinned_major`.

## 지원 등급 · 권고 (window = 3)

| lag | 등급 | 권고 | 의미 |
|:-:|---|---|---|
| `< 0` | `AHEAD` | `REVIEW` | 핀이 스냅샷보다 앞섬 — 스냅샷 stale/프리릴리스 확인 |
| `0` | `CURRENT` | `WITHIN_SLA` | 최신 stable |
| `1` | `SUPPORTED` | `WITHIN_SLA` | 지원 창 내부 |
| `2` | `ENDING` | `PLAN_UPGRADE` | 창의 마지막 칸 — 다음 상류 major 출시 시 EOL |
| `≥ 3` | `EOL` | `UPGRADE_NOW` | 지원 창 밖 — 보안 백포트 종료 |

경계는 `SUPPORT_WINDOW_MAJORS` 값과 무관하게 명확하다(`ENDING` 을 `EOL`
*앞에서* 검사).

## 소스 빌드의 기준 버전

2026년 12월 16일 [Electron 공식 릴리스](https://releases.electronjs.org/release/v45.7.0)에서 확인한 안정 버전은 45.7.0입니다. [지원 정책](https://www.electronjs.org/docs/latest/tutorial/electron-timelines)에 따라 최신 안정 메이저 세 개를 지원 대상으로 봅니다. 이 날짜와 메이저는 `OBSERVED_LATEST_AS_OF`와 `OBSERVED_LATEST_STABLE_MAJOR`에 따로 기록합니다. 명령을 실행해도 인터넷에서 자동 갱신하지 않습니다.

- `package.json`에 Electron 버전을 정확하게 적습니다. 루트에 npm 잠금 파일이 없어서 `^39.8.5` 같은 범위만으로는 Dependabot이 설치 버전을 특정할 수 없었습니다. [이전 실행 기록](https://github.com/sun475300-sudo/swarm-drone-atc/actions/runs/49783805309)에서 이 오류를 확인할 수 있습니다.
- `python -m simulation.electron_lts_policy --status`는 기준일에 메이저 45를 `CURRENT`, 이전 39를 `EOL`로 분류합니다. 이 판정은 소스 매니페스트에만 적용되며 과거에 배포한 설치 파일은 별도로 확인합니다.
- [Windows 실행 검사](../../tests/e2e/smoke_desktop_app.mjs)는 패키지에 포함된 런타임을 읽어 `package.json`과 대조하고 3D 렌더링과 메뉴 이동을 점검합니다. 지원 등급만으로 개별 보안 패치나 다른 의존성의 상태를 판정할 수 없습니다.

### 버전 변경 순서

1. 공식 안정 릴리스와 Node.js 요구 버전을 확인합니다. Electron 45.7.0의 npm 패키지는 Node.js 22.12 이상을 요구합니다.
2. 루트에서 `npm install --save-dev --save-exact electron@45.7.0`처럼 정확한 버전을 지정합니다. 메이저 변경은 수동 검토하며 [Dependabot 설정](../../.github/dependabot.yml)을 유지합니다.
3. 메이저 변경 시 관측 기준일, 정책 테스트의 승인 메이저, 양쪽 README를 함께 검토합니다. 과거 39 버전의 지원 종료 회귀 테스트는 유지합니다.
4. `python -m pytest tests/test_electron_lts_policy.py`와 [데스크톱 빌드](../../.github/workflows/desktop-build.yml) 세 종류를 확인합니다. 새 설치 파일을 배포할 때에는 별도 릴리스 절차가 필요합니다.

### 교훈 — 32 → 39 표류

v1.5.0 데스크탑 빌드는 Electron 32 로 동결되었고, 핀은 그 뒤 39 로 점프했다.
32 는 39 출시 시점에 이미 *7 major* 뒤(`assess(ElectronRuntime(32, 39))` →
`EOL, lag=7`)였다 — 지원 창의 두 배 이상으로, 오랜 기간 EOL 런타임으로
빌드된 셈이다. 본 정책은 그 표류가 *조용히* 일어나지 않도록, 핀이 창 끝에
닿는 순간(`ENDING`) `PLAN_UPGRADE`, 창을 벗어나면(`EOL`) `UPGRADE_NOW` 를
결정적으로 권고한다.

## CLI

```bash
python -m simulation.electron_lts_policy --policy    # 정책 매트릭스
python -m simulation.electron_lts_policy --status    # 리포 핀 실측 판정
python -m simulation.electron_lts_policy --demo      # 예시 평가
python -m simulation.electron_lts_policy --manifest  # 정책 매니페스트(JSON)
```
