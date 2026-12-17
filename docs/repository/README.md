# SDACS 저장소 길잡이 · File catalogue

[프로젝트 소개](../../README.md) · [English](../../README.en.md) · [문서 주제별 찾기](../INDEX.md) · [이동 전후 경로](moved.md)

처음이라면 **01 → 02 → 05** 순서로 일정 비교 예제, 시뮬레이터, 검증 절차를 살펴보세요. 소개 페이지는 **06**, 보고서·발표 자료는 **07**, 빌드와 배포 절차는 **08**에 있습니다.

Choose a numbered section, then use Ctrl+F / ⌘F for a file or folder name. Each tracked path appears in exactly one section. The root listing on GitHub keeps its default sort.

| 순서 | 무엇을 찾으시나요? | 추적 파일 수 |
|---:|---|---:|
| 01 | [소개와 실행 · Start](01-start.md) | 17 |
| 02 | [예약과 시뮬레이션 · Simulation](02-simulation.md) | 598 |
| 03 | [서비스와 화면 · Software](03-software.md) | 267 |
| 04 | [입력과 실험 · Data](04-data.md) | 183 |
| 05 | [검증과 실증 · Validation](05-validation.md) | 344 |
| 06 | [공개 사이트와 배포본 · Website](06-website.md) | 106 |
| 07 | [연구와 발표 · Research](07-research.md) | 223 |
| 08 | [빌드와 운영 · Delivery](08-delivery.md) | 136 |
| 09 | [협업과 설정 · Project](09-project.md) | 88 |
| 10 | [이전 자료 · Archive](10-archive.md) | 277 |
| | **전체 · Total** | **2,239** |

## 원본을 수정하는 곳

| 대상 | 편집할 파일 | 갱신 명령 |
|---|---|---|
| 소개 페이지 | [docs/index.html](../index.html) | 정적 HTML 직접 편집 |
| 신호등 체험 | [Python](../../examples/sky_signal.py) · [HTML 템플릿](../../examples/sky_signal.html.in) | `python -m examples.sky_signal --html docs/sky-signal.html` |
| 3D 화면 | [swarm_3d_simulator.html](../../swarm_3d_simulator.html) | `python scripts/build_simulator.py` |
| 전체 파일 목록 | [분류 규칙](../../scripts/repository_index.py) | 파일 추가·이동 후 `git add`로 대상 경로를 등록하고 `python scripts/repository_index.py` 실행 |

목록은 Git에 등록된 경로를 기준으로 생성합니다. 로컬 캐시와 임시 결과는 제외됩니다. `python scripts/repository_index.py --check`로 누락과 오래된 목록을 확인합니다.
