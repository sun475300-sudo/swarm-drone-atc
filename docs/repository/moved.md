# 정리 전후의 경로 · Moved files

[전체 순서](README.md) · [시작하기](../../README.md) · [배포 절차](../../deployment/README.md)

- **실행**은 저장소 루트에서 시작합니다. `python main.py`, `RUN_SIMULATOR.bat`, `python scripts/serve.py`와 3D 화면의 원본 경로는 그대로입니다. 별도 프로토타입은 `python -m examples.demo_simulation`으로 실행합니다.
- **보고서 생성기와 그림**은 [scripts/reports](../../scripts/reports)에 모았습니다. 문서와 슬라이드 출력 위치는 기존 `docs/report`, `docs/presentation`입니다.
- **이전 자료**는 [archive](../../archive)에 보관합니다. 과거 화면 캡처, 일회성 도구와 배포 파일을 현재 실행 결과와 구분했습니다.
- **웹 문서**는 [guides](../guides)로 옮겼습니다. `docs/docs/`에 중복되던 Markdown 네 파일은 원본과 내용이 일치해 통합했습니다. 내용이 달랐던 GPU 보고서는 [이전 웹 버전](../archive/gpu_benchmark_report_site.md)을 보존했습니다.
- 이전 **GitHub Pages** 주소는 [배포용 경로표](../../scripts/prepare_pages.py)로 유지합니다. 과거 GitHub 파일 링크는 아래 새 경로를 사용하세요. [정리 직전 스냅샷](https://github.com/sun475300-sudo/swarm-drone-atc/tree/0f718ec0d70650dc811c8d8bd0f834c117ef8f76)도 열 수 있습니다.

| 이전 파일 또는 폴더 | 현재 위치 |
|---|---|
| `launch_demo.ps1` | [scripts/launch_demo.ps1](../../scripts/launch_demo.ps1) · Windows 발표용 실행기 |
| `Dockerfile.gpu` · `docker-compose.gpu.yml` | [docker/](../../docker/README.md) · GPU 구성 |
| `Dockerfile.reproducible` · `docker-compose.reproducible.yml` | [docker/](../../docker/README.md) · 실험 재현용 구성 |
| `VERSION.md` | [docs/VERSION.md](../VERSION.md) |
| `STATUS_REPORT.md` | [2026년 7월 보고서](../archive/STATUS_REPORT.md) · [최근 실행 점검](../validation/run-report.md) |
| `visualization/`의 HTML 사본 2개 | [군집 원본](../../swarm_3d_simulator.html) · [해양 원본](../../maritime_detection_simulator.html) |
| `build/simulator/`의 생성물 7개 | `python scripts/build_simulator.py`로 생성 · [검증 방법](../../deployment/README.md) |
| `API_IMPLEMENTATION.md` | [`api/IMPLEMENTATION.md`](../../api/IMPLEMENTATION.md) |
| `output/playwright` | [`archive/browser-checks/screenshots`](../../archive/browser-checks/screenshots) |
| `.playwright-cli` | [`archive/browser-checks/snapshots`](../../archive/browser-checks/snapshots) |
| `_deploy_pages.bat` | [`archive/legacy-release/_deploy_pages.bat`](../../archive/legacy-release/_deploy_pages.bat) |
| `_diff.bat` | [`archive/legacy-release/_diff.bat`](../../archive/legacy-release/_diff.bat) |
| `_m.bat` | [`archive/legacy-release/_m.bat`](../../archive/legacy-release/_m.bat) |
| `reports/branch_merge_plan.md` | [`archive/legacy-release/branch_merge_plan.md`](../../archive/legacy-release/branch_merge_plan.md) |
| `COMMIT_PUSH.bat` | [`archive/legacy-release/COMMIT_PUSH.bat`](../../archive/legacy-release/COMMIT_PUSH.bat) |
| `DEPLOY_PAGES.bat` | [`archive/legacy-release/DEPLOY_PAGES.bat`](../../archive/legacy-release/DEPLOY_PAGES.bat) |
| `MERGE_ALL_BRANCHES_TO_MAIN.bat` | [`archive/legacy-release/MERGE_ALL_BRANCHES_TO_MAIN.bat`](../../archive/legacy-release/MERGE_ALL_BRANCHES_TO_MAIN.bat) |
| `PUSH_FIX_TO_MAIN.bat` | [`archive/legacy-release/PUSH_FIX_TO_MAIN.bat`](../../archive/legacy-release/PUSH_FIX_TO_MAIN.bat) |
| `README_KO.txt` | [`archive/legacy-release/README_KO.txt`](../../archive/legacy-release/README_KO.txt) |
| `patch_report_images.py` | [`archive/legacy-reports/patch_report_images.py`](../../archive/legacy-reports/patch_report_images.py) |
| `sites/sdacs-deploy-linux.tgz` | [`archive/site-packages/sdacs-deploy-linux.tgz`](../../archive/site-packages/sdacs-deploy-linux.tgz) |
| `sites/sdacs-deploy.tgz` | [`archive/site-packages/sdacs-deploy.tgz`](../../archive/site-packages/sdacs-deploy.tgz) |
| `run_vllm.sh` | [`chatbot/run_vllm.sh`](../../chatbot/run_vllm.sh) |
| `DEPLOY_README.md` | [`deployment/README.md`](../../deployment/README.md) |
| `docs/docs/architecture.md` | [`docs/architecture.md`](../../docs/architecture.md) |
| `docs/CODEX_PLAN.md` | [`docs/archive/CODEX_PLAN.md`](../../docs/archive/CODEX_PLAN.md) |
| `docs/final_status_summary.md` | [`docs/archive/final_status_summary.md`](../../docs/archive/final_status_summary.md) |
| `docs/docs/gpu_benchmark_report.md` | [`docs/archive/gpu_benchmark_report_site.md`](../../docs/archive/gpu_benchmark_report_site.md) |
| `docs/POST_200_DIRECTIONS.md` | [`docs/archive/POST_200_DIRECTIONS.md`](../../docs/archive/POST_200_DIRECTIONS.md) |
| `docs/PR_CLEANUP.md` | [`docs/archive/PR_CLEANUP.md`](../../docs/archive/PR_CLEANUP.md) |
| `docs/precision_review_report.md` | [`docs/archive/precision_review_report.md`](../../docs/archive/precision_review_report.md) |
| `docs/verification_report.md` | [`docs/archive/verification_report.md`](../../docs/archive/verification_report.md) |
| `docs/docs/architecture.html` | [`docs/guides/architecture.html`](../../docs/guides/architecture.html) |
| `docs/docs/gpu-benchmark.html` | [`docs/guides/gpu-benchmark.html`](../../docs/guides/gpu-benchmark.html) |
| `docs/docs/midterm-presentation-script.html` | [`docs/guides/midterm-presentation-script.html`](../../docs/guides/midterm-presentation-script.html) |
| `docs/docs/presentation-script.html` | [`docs/guides/presentation-script.html`](../../docs/guides/presentation-script.html) |
| `docs/docs/user-manual.html` | [`docs/guides/user-manual.html`](../../docs/guides/user-manual.html) |
| `docs/PERMALINK_GUIDE.md` | [`docs/maintenance/PERMALINK_GUIDE.md`](../../docs/maintenance/PERMALINK_GUIDE.md) |
| `docs/TBD_PLACEHOLDERS_CHECKLIST.md` | [`docs/maintenance/TBD_PLACEHOLDERS_CHECKLIST.md`](../../docs/maintenance/TBD_PLACEHOLDERS_CHECKLIST.md) |
| `docs/docs/midterm_presentation_script.md` | [`docs/midterm_presentation_script.md`](../../docs/midterm_presentation_script.md) |
| `docs/docs/presentation_script.md` | [`docs/presentation_script.md`](../../docs/presentation_script.md) |
| `docs/presentation_remaining_tasks.md` | [`docs/presentation/presentation_remaining_tasks.md`](../../docs/presentation/presentation_remaining_tasks.md) |
| `docs/qa_response_card.md` | [`docs/presentation/qa_response_card.md`](../../docs/presentation/qa_response_card.md) |
| `docs/rehearsal_script.md` | [`docs/presentation/rehearsal_script.md`](../../docs/presentation/rehearsal_script.md) |
| `docs/docs/user_manual.md` | [`docs/user_manual.md`](../../docs/user_manual.md) |
| `demo_simulation.py` | [`examples/demo_simulation.py`](../../examples/demo_simulation.py) |
| `PROTOTYPE_FRAMEWORK.md` | [`examples/PROTOTYPE_FRAMEWORK.md`](../../examples/PROTOTYPE_FRAMEWORK.md) |
| `test_results_20runs.json` | [`results/baseline/test_results_20runs.json`](../../results/baseline/test_results_20runs.json) |
| `gen_presentation_v7.py` | [`scripts/reports/gen_presentation_v7.py`](../../scripts/reports/gen_presentation_v7.py) |
| `gen_report_v6.py` | [`scripts/reports/gen_report_v6.py`](../../scripts/reports/gen_report_v6.py) |
| `gen_report_v7_easy.py` | [`scripts/reports/gen_report_v7_easy.py`](../../scripts/reports/gen_report_v7_easy.py) |
| `v5_images` | [`scripts/reports/v5_images`](../../scripts/reports/v5_images) |
