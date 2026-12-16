# 이전 버전 보고서 재현

이 폴더의 스크립트는 [그림 15개](v5_images)를 사용해 당시 버전의 보고서와 발표 자료를 다시 만듭니다. 프로그램이 저장소의 **기존 출력 문서를 덮어쓰므로** 재현은 별도 작업 사본에서 하세요. 현재 지표는 [실행 보고서](../../docs/validation/run-report.md)에서 확인합니다.

| 루트에서 실행할 명령 | 필요한 패키지 | 결과 |
|---|---|---|
| `python scripts/reports/gen_report_v6.py` | python-docx | [기술 보고서 v6](../../docs/report/SDACS_Final_Report_v6.docx) |
| `python scripts/reports/gen_report_v7_easy.py` | python-docx | [쉬운 설명 v7](../../docs/report/SDACS_Final_Report_v7_Easy.docx) |
| `python scripts/reports/gen_presentation_v7.py` | python-pptx | [발표 v7](../../docs/presentation/SDACS_Presentation_v7.pptx) |
