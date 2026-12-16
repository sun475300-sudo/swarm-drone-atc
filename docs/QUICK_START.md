# SDACS 빠른 시작

1. [하늘의 신호등](https://sun475300-sudo.github.io/swarm-drone-atc/sky-signal.html)에서 원안, 촬영 연기, 촬영 먼저를 비교합니다.
2. [3D 시뮬레이터](https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html)에서 시나리오를 선택하고 시작과 일시정지를 눌러 상태를 대조합니다.
3. [Python 실행과 읽기 전용 브리지](../README.md#개발과-검증), [실증 자료](validation/README.md), [전체 파일 순서](repository/README.md)를 확인합니다.

아래는 v1.5.0의 기존 3D 데모와 실행 방법입니다.

## 목차 (Contents)

- [🚀 즉시 실행 (3 가지 방법)](#-즉시-실행-3-가지-방법)
- [🎬 200 Phase 자동 데모 (60초)](#-200-phase-자동-데모-60초)
- [🎮 핵심 5 명령 (초보자)](#-핵심-5-명령-초보자)
- [🎯 Phase 200 = Unity 도달](#-phase-200--unity-도달)
- [📚 다음 단계](#-다음-단계)
- [❓ 트러블슈팅](#-트러블슈팅)

---

## 🚀 즉시 실행 (3 가지 방법)

| 방법 | 설치 | 인터넷 | 실행 |
|---|---|---|---|
| **A) 웹** | 불필요 | 필요 | GitHub Pages Live 링크 접속 |
| **B) 로컬 서버** | Python | 불필요 | `RUN_SIMULATOR.bat` 또는 `python scripts/serve.py` |
| **C) 데스크탑 앱** | 설치 파일 | 불필요 | OS별 설치 후 실행 |

> ⚠️ **더블클릭 주의:** 3D 웹 시뮬레이터(`swarm_3d_simulator.html` / `maritime_detection_simulator.html`)는 Three.js를 ES module로 로드합니다. HTML을 `file://` 로 더블클릭하면 브라우저 CORS 정책에 막혀 **흰 화면**만 뜹니다. 아래 A/B/C 방법 중 하나로 여세요.

### A) 웹 (가장 빠름, 설치 불필요)

브라우저로 GitHub Pages Live 링크에 바로 접속합니다:

```
https://sun475300-sudo.github.io/swarm-drone-atc/swarm_3d_simulator.html
```

### B) 로컬 서버 (오프라인 가능)

로컬 HTTP 서버를 띄운 뒤 브라우저로 여는 방식입니다. `file://` 더블클릭 대신 아래 런처를 사용하세요.

**Windows (더블클릭):**

```
RUN_SIMULATOR.bat
```

저장소 루트의 `RUN_SIMULATOR.bat` 을 더블클릭하면 로컬 서버가 뜨고 브라우저가 자동으로 열립니다.

**CLI (모든 OS):**

```bash
python scripts/serve.py                    # 군집 드론 시뮬레이터
python scripts/serve.py --page maritime    # 해양 소형선 감지 시뮬레이터
```

**Dash 3D 대시보드:**

```bash
python main.py visualize
```

→ 브라우저에서 `http://localhost:8050` 접속.

### C) 데스크탑 앱 (Win/Mac/Linux)

[GitHub Releases v1.5.0](https://github.com/sun475300-sudo/swarm-drone-atc/releases/tag/v1.5.0) 에서 OS별 파일 다운로드:

| OS | 파일 |
|---|---|
| Windows | `SDACS-Simulator-1.5.0-Setup.exe` |
| macOS | `SDACS-Simulator-1.5.0-x64.dmg` 또는 `*-arm64.dmg` |
| Linux | `SDACS-Simulator-1.5.0-x86_64.AppImage` |

## 🎬 200 Phase 자동 데모 (60초)

브라우저로 시뮬레이터 연 뒤 콘솔(F12) 열고 한 줄 입력:

```javascript
fetch('https://raw.githubusercontent.com/sun475300-sudo/swarm-drone-atc/main/docs/demo/all_phases_showcase.js').then(r=>r.text()).then(eval);
```

→ ATC 명령부터 Phase 200 Unity 도달까지 자동 시연 + 30초 화면 녹화.

## 🎮 핵심 5 명령 (초보자)

콘솔에 차례로 입력:
```javascript
// 1. 시뮬레이션 시작
window._sdacs.startSim();

// 2. 첫 드론 선택 + 정지 명령
const id = window._sdacs.selectDrone(0);
window._sdacs.atcCommand(id, 'HOLD');

// 3. 시네마틱 모드 (태양 + 비)
window._sdacs.setSunCycle(true);
window._sdacs.setRain(true, 0.5);

// 4. AI Copilot (한국어 자연어)
const plan = window._sdacs.copilotPlan('모든 드론 귀환');
window._sdacs.copilotExecute(plan);

// 5. 적대 드론 + 방어 동시 시연
window._sdacs.spawnAdversarial('decoy');
window._sdacs.enableCuas(true);
window._sdacs.setCuasMode('rf_jam');
```

## 🎯 Phase 200 = Unity 도달

```javascript
window._sdacs.p200UnityAchieved();
// → { phase: 200, message: 'SDACS = 𝟏 (Unity). All Phases Complete.' }
```

## 📚 다음 단계

| 목적 | 문서 |
|---|---|
| 407 API 전체 보기 | [SDACS_API.md](SDACS_API.md) |
| Phase 매트릭스 시각 인덱스 | [phase_matrix.html](phase_matrix.html) |
| TypeScript 타입 정의 (IDE autocomplete) | [sdacs.d.ts](sdacs.d.ts) |
| 모든 Phase 단계별 설명 | [SIMULATOR_MEGA_PLAN.md](SIMULATOR_MEGA_PLAN.md) ~ [POST_UNIVERSE_PLAN](SIMULATOR_POST_UNIVERSE_PLAN.md) |
| 데스크탑 v1.5.0 직접 빌드 | [RELEASE_GUIDE.md](RELEASE_GUIDE.md) |
| 졸업 심사 보고서 | [SDACS_Capstone_Report_v200.docx](report/SDACS_Capstone_Report_v200.docx) |
| IROS 2026 §4-§7 | [SDACS_IROS_2026_sections_4to7.pdf](paper/SDACS_IROS_2026_sections_4to7.pdf) |

## ❓ 트러블슈팅

| 증상 | 원인 → 해결 |
|---|---|
| **흰 화면** | HTML을 `file://` 로 더블클릭했거나 인터넷 연결 없음 → 로컬 서버로 실행 (`RUN_SIMULATOR.bat` 또는 `python scripts/serve.py`) |
| **WebGL 안 됨** | 브라우저 hardware acceleration 활성화 |
| **콘솔 명령 안 먹음** | `window._sdacs` 가 `undefined` 라면 시뮬 초기화 완료 대기 (2-3초) |
| **VR 모드 안 보임** | WebXR 미지원 브라우저 → Chrome/Edge + HTTPS 환경 필요 |

---

SDACS = 𝟏 (Unity). All 200 Phases Complete.
