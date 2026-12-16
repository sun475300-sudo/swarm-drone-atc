# 검증 자료 사용 순서

**첫 실행은 모의 자료만 사용합니다.** 아래 표에서 01~03은 소프트웨어 확인, 04~05는 현장 관찰을 준비하는 단계입니다.

| 순서 | 목적 | 열어 볼 파일 |
|---:|---|---|
| 01 | 예약 중복과 촬영 마감의 차이 알기 | [웹 체험](https://sun475300-sudo.github.io/swarm-drone-atc/sky-signal.html) · [예제 코드](../../examples/sky_signal.py) |
| 02 | 일정 10건을 45쌍으로 비교하기 | [입력 CSV](sample-schedule.csv) · [예시 기준표](sample-reference.csv) · [비교 코드](../../examples/check_schedule.py) |
| 03 | 실행 오류와 수정 결과 확인하기 | [실행 점검 보고서](run-report.md) · [자동 시험](../../tests/) |
| 04 | 독립 검토와 실증 준비하기 | [실증 절차와 중단 기준](field-trial.md) · [기존 외부 실행 체크리스트](../EXTERNAL_EXECUTION_CHECKLIST.md) |
| 05 | 버전과 근거를 기록하기 | [빈 시험 일지](trial-log.csv) · [재현성 가이드](../REPRODUCIBILITY.md) |

## 예시를 재현하는 명령

저장소 루트에서 Python 3.10 이상으로 실행합니다. 표준 라이브러리와 저장소의 예약 모듈을 사용합니다.

```sh
python -m examples.sky_signal --html build/sky-signal.html
python -m examples.check_schedule docs/validation/sample-schedule.csv --template --output build/review-sheet.csv
python -m examples.check_schedule docs/validation/sample-schedule.csv --reference docs/validation/sample-reference.csv --output build/schedule-check.csv
```

`build/review-sheet.csv`에는 예측값이 없습니다. 사람이 검토할 때는 이 표의 `expected` 열을 채워 별도 파일로 저장한 다음 `--reference`에 그 파일을 지정하세요. 두 CSV 출력 파일이 이미 있으면 새 이름을 사용합니다.

예시 결과는 **45쌍 중 중복 6쌍, 비중복 39쌍**입니다. 제공한 기준표는 규칙 확인용 합성 자료입니다. 현장 정확도 추정에는 독립적인 검토 자료가 필요합니다.

[전체 파일 순서](../repository/README.md) · [프로젝트로 돌아가기](../../README.md)
