# 문서와 공개 사이트

이 폴더는 [소개 사이트](https://sun475300-sudo.github.io/swarm-drone-atc/)로 그대로 공개됩니다.

| 찾는 내용 | 문서 |
|---|---|
| 설치와 사용법 | [사용자 매뉴얼](user_manual.md) |
| 내부 구조와 회피 방식 | [구조](architecture.md) |
| 시험 결과와 한계 | [실행 점검 보고서](validation/run-report.md) · [결과 재현](REPRODUCIBILITY.md) |
| 현장 실증 준비 | [검증 자료](validation/README.md) · [실증 절차](validation/field-trial.md) |
| 실기체 연결 | [MAVLink 규격](MAVLINK_SPEC.md) · [HITL 점검표](HITL_CHECKLIST.md) |
| 브라우저 시뮬레이터 | [콘솔 API](SDACS_API.md) · [해양 탐지 모델](maritime_detection_technical.md) · [전송 규격](schemas/telemetry.schema.json) |
| 알고리즘 근거 | [APF 수렴](APF_CONVERGENCE_PROOF.md) · [CBS 완전성과 최적성](CBS_COMPLETENESS_OPTIMALITY.md) · [GPU 비교](gpu_benchmark_report.md) |
| 보고서와 발표 | [보고서](report/) · [발표 자료](presentation/) · [논문 초안](paper/README.md) · [특허 준비 자료](patent/README.md) |
| 배포 | [배포 안내](RELEASE_GUIDE.md) |

`simulator.html`과 `maritime_detection_simulator.html`이 브라우저 시뮬레이터의 원본입니다. 고친 뒤에는
`python scripts/serve.py`로 열어 확인하세요.
