# 논문 초안

**투고한 논문이 아닙니다.** 아래 표의 문제를 해결하기 전에는 수치를 인용하지 마세요.

| 파일 | 내용 | 상태 |
|---|---|---|
| [PAPER_DRAFT.md](PAPER_DRAFT.md) | 영문 초안 | 5절 표는 저장된 실험 자료와 일치. 비교 대상 "SDACS"가 관제 엔진이 아니라 근사 모델 |
| [latex/](latex/), [IROS 형식 PDF](SDACS_IROS_2026_sections_4to7.pdf) | 4~7절 별도 원고 | **저장된 실험 자료로 확인할 수 없는 수치가 있어 다시 써야 함** |
| [data/benchmark_900runs.csv](data/benchmark_900runs.csv) | 표준 시나리오 7종 × 시드 30개와 부하 시나리오 3종 × 시드 5개를 네 방법(ORCA·VO·CBS·SDACS 근사 모델)으로 실행 | 5절 표와 그림의 원자료 |
| [figs/](figs/) | 그림과 생성 코드 | 원자료로 다시 만들 수 있음 |
| [PRIOR_WORK_SURVEY.md](PRIOR_WORK_SURVEY.md), [refs/](refs/) | 선행 연구와 참고문헌 | 투고 전 원문 대조 필요 |
| [PAPER_TOPIC.md](PAPER_TOPIC.md), [EVALUATION_METRICS.md](EVALUATION_METRICS.md) | 주제 선정과 지표 정의 | – |

## 투고 전에 해결할 문제

1. **ORCA와 CBS의 결과는 회피 없는 직선 비행입니다.** `rvo2`가 설치되지 않은 환경에서 ORCA는 목적지로 곧장 날았고, CBS는 구현된 적이
   없었습니다. 원자료 450회 모두 경로 효율이 정확히 1.0입니다. "SDACS가 ORCA·CBS보다 안전하다"는 결론은 이 자료로 낼 수 없습니다.
   2027-01-02에 두 방법을 실제로 연결했고, 새 결과는 [비교 방법 안내](../../benchmarks/baselines/README.md)에 있습니다.
   원자료 CSV와 초안의 표는 아직 예전 값입니다.
2. **"SDACS"도 전체 시스템이 아닙니다.** [SDACS 어댑터](../../benchmarks/baselines/sdacs/adapter.py)는 시차 출발과 APF만 씁니다.
   CBS 경로 계획, 관제 권고, Remote ID, LAANC는 들어 있지 않습니다. `SwarmSimulator`를 어댑터 규약에 연결해 900회를 다시 실행해야
   "SDACS와 ORCA·CBS의 비교"라고 쓸 수 있습니다.
3. **시나리오 조건이 적용되지 않았습니다.** 벤치마크 실행기는 공역 크기, 대수, 속도 제한, 시간만 읽습니다. 비행금지구역, 폭풍, 통신 두절,
   유인기, 침입 기체는 시나리오 파일에 적혀 있을 뿐 모의하지 않습니다.
4. **규제 지표는 측정값이 아니었습니다.** 원자료의 `RID_CR` 1.0과 `LAANC_latency_ms`는 코드에 적어 둔 값이라 2026-12-24에
   생성 코드를 지웠습니다. 초안에서 이 두 지표를 결과로 쓴 문장을 빼야 합니다.
5. **회피 엔진이 바뀌었습니다.** 2026-12-24에 권고가 실제 기동으로 이어지지 않던 문제를 고쳤습니다. 그 전에 얻은 모의 비행 수치는
   현재 코드의 결과가 아닙니다.
