# Claude Code 인수인계
> **2026-12-26 원격 확인:** GitHub에는 `main` 브랜치 1개와 열린 PR 0개가 보인다. 아래 1번의 병합 브랜치 삭제는 현재 대상이 없으며, 태그 목록에 `pre-cleanup-20261224`는 없다. 명령 실행 전 원격 상태를 다시 확인한다. 로컬 사본의 변경 사항과 테스트, 실기체는 이번에 확인하지 않았다.

**2026-12-25 기준.** 다른 세션이 이 저장소의 작업을 이어받을 때 읽는 문서입니다. 아래 "남은 일"을 모두 끝내면 이 파일을 지우세요.

## 시작하기 전에

```sh
git fetch origin && git switch main && git pull --ff-only
python -m venv .venv && source .venv/bin/activate      # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,api,hardware]"
python -m pytest tests/ --ignore=tests/e2e             # 약 3분, 1,059개 통과가 기준
```

- 의존성 점검과 README 점검을 하는 예약 세션이 매일 새 브랜치를 만들거나 `main`에 직접 올립니다. 올리기 직전에 `git fetch`로 확인하고, 강제 푸시는 하지 마세요.
- [CLAUDE.md](../CLAUDE.md)의 규칙을 따릅니다. 푸시하면 `.claude/update-changelog.py`가 [CHANGELOG.md](../CHANGELOG.md) 아래쪽 표에 한 줄을 추가하고 커밋할 수 있습니다.

## 끝난 일

- 브랜치 22개의 내용을 `main`에 합쳤습니다. 이름만 남은 브랜치가 있습니다(아래 1번). 이 과제와 관계없는 파일, 엔진과 연결되지 않은 모듈, 중복 사본을 지웠습니다.
- 회피 엔진, 시나리오, 대시보드, 웹 API, MAVLink 연결, 벤치마크의 결함을 고쳤습니다. 증상과 원인은 [실행 점검 보고서](validation/run-report.md) 03절에 있습니다.
- 정리 전 상태는 커밋 `ea22448cfea4354df365bc119278eb62032c5069`입니다. 파일 하나를 되살리려면 이렇게 합니다.

```sh
git show ea22448:경로/파일이름 > 경로/파일이름
```

## 남은 일

순서대로 하면 됩니다. 각 항목은 따로 끝낼 수 있습니다.

1. **합친 브랜치를 지우고, 정리 전 상태에 태그를 단다.** 이전 세션은 브랜치를 지우거나 태그를 올릴 수 없는 환경이었습니다. 첫 명령은 `main`에 모두 들어 있는 브랜치만 골라 지웁니다.
   ```sh
   git fetch --prune origin
   git branch -r --merged origin/main --format='%(refname:lstrip=3)' | grep -vx -e main -e HEAD | xargs -r git push origin --delete
   git tag -a pre-cleanup-20261224 ea22448cfea4354df365bc119278eb62032c5069 -m "정리 전 상태"
   git push origin pre-cleanup-20261224
   ```
2. **이착륙장 둘레의 충돌.** 600초 시험에서 100대는 25회에 2건, 200대는 15회에 1건, 240대는 5회에 0건이 남습니다. 이륙을 막 마친 기체가 옆 기체 쪽으로 출발할 때, 착륙 중인 기체 아래로 회피할 때, 회피를 마치고 경로로 돌아올 때 나왔습니다. `AirspaceController`는 이착륙 중인 기체에 권고를 보내지 않고, 이륙 중인 기체가 어느 쪽으로 출발할지 예측하지 않습니다. 아래 "시도했지만 넣지 않은 방법"을 먼저 읽으세요.
3. **비교 실험 다시 하기.** ORCA, CBS, 실제 SDACS 엔진을 모두 연결해 다시 쟀습니다([결과](../benchmarks/baselines/README.md)). 논문 표는 아직 예전 값입니다. [논문 안내](paper/README.md)에 해결할 순서가 있습니다.
4. 나머지는 [ROADMAP.md](../ROADMAP.md)에 있습니다.

## 시도했지만 넣지 않은 방법

600초 20회(20·50·100대, 풍속 12 m/s 50대)로 비교했습니다. 회피 규칙을 바꾸면 같은 조건으로 다시 재고, 충돌이 늘면 되돌리세요.

| 바꾼 것 | 충돌 | 근접 | 판단 |
|---|---:|---:|---|
| 척력(APF)에 맡기는 기준을 8초에서 4초로 | 5 | 13 | 되돌림. 세 기체가 얽히면 한 번의 선회보다 척력이 나음 |
| 선회 중에도 고도 변경을 유지 | 0 | 2 | 적용 |
| 위에 더해, 고도가 비어 있으면 4~8초에도 고도 변경 | 0 | 1 | 적용 (현재) |
| 선회량을 지금 방향 기준으로 계산 | – | – | 측정하지 못함. 이미 선회 중인 기체에 같은 방향 권고가 또 오면 지금은 더 돌지 않음 |

기체 수가 50·100·150대를 넘으면 분리 간격을 1.1·1.3·1.5배로 넓히는 규칙도 확인했습니다. 규칙을 아예 빼면 200대 20회에서 충돌은 1건으로 같고 근접이 7건에서 12건으로 늘어 되돌렸습니다. 지금은 넓힐 자리가 없는 좁은 공역에서만 적용하지 않습니다. 1 km²에 200대를 넣은 시험에서 비행 방향에 따라 순항 고도를 나누는 방법은 효과가 없었습니다(한 시드).

## 건드리면 안 되는 것

- **공개 주소.** 인쇄한 QR 코드가 `/`, `/go.html`, `/swarm_3d_simulator.html`, `/swarm_3d_simulator_v2.html`, `/report/SDACS_Final_Report_v6.docx`를 가리킵니다. `docs/`는 그대로 사이트로 공개됩니다.
- **다른 저장소가 쓰는 파일.** Drone-Soccer-Simulator가 `simulation/apf_engine/apf.py`와 `LICENSE`를 읽습니다. 바꾸면 그쪽의 `Bridge/test_sdacs_bridge.py`를 `SDACS_REPO=이 저장소 경로`로 실행하세요.
- **벤치마크 해시.** 결과가 바뀌는 수정이면 이유를 확인한 뒤 `python scripts/reproduce/verify_canonical_hashes.py --capture`로 다시 기록합니다([재현성 가이드](REPRODUCIBILITY.md)).
- **수치.** 새로 재지 않은 값을 문서에 적지 마세요. 보고서의 표는 모두 다시 실행해서 얻은 값입니다.

## 다 됐는지 확인하는 방법

```sh
ruff check src/ simulation/ --select=E9,F63,F7,F82,W,I && mypy src/
python -m pytest tests/ --ignore=tests/e2e
python scripts/reproduce/verify_canonical_hashes.py     # requirements.lock.txt로 만든 환경에서
npm --prefix frontend ci && npm --prefix frontend test && npm --prefix frontend run build
```

올린 뒤에는 [GitHub Actions](https://github.com/sun475300-sudo/swarm-drone-atc/actions)의 CI, Security Audit, Simulator Smoke Test가 모두 초록색인지 확인합니다.
