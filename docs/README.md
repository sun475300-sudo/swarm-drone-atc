# SDACS 웹사이트와 문서

[소개 사이트](https://sun475300-sudo.github.io/swarm-drone-atc/) · [프로젝트 README](../README.md) · [English](../README.en.md) · [전체 파일 순서](repository/README.md)

## 처음 방문했다면

| 순서 | 목적 | 열어 볼 문서 |
|---:|---|---|
| 01 | 프로젝트와 일정 체험 | [소개 페이지](https://sun475300-sudo.github.io/swarm-drone-atc/) · [하늘의 신호등](https://sun475300-sudo.github.io/swarm-drone-atc/sky-signal.html) |
| 02 | 3D 모의 비행 | [빠른 시작](QUICK_START.md) · [브라우저 시뮬레이터](https://sun475300-sudo.github.io/swarm-drone-atc/simulator.html) |
| 03 | 코드와 연동 범위 | [아키텍처](architecture.md) · [브라우저 API](SDACS_API.md) · [스냅샷 규격](schemas/telemetry.schema.json) |
| 04 | 실증 준비 | [검증 자료](validation/README.md) · [실행 점검 결과](validation/run-report.md) · [현장 관찰 절차](validation/field-trial.md) |
| 05 | 발표·연구 자료 | [보고서](report/) · [발표](presentation/) · [논문](paper/) · [산학 협업](track_f/) |
| 06 | 추가 문서 찾기 | [주제별 색인](INDEX.md) · [이전 경로 찾기](repository/moved.md) · [과거 기록](archive/) |

## 편집과 미리보기

명령은 저장소 루트에서 실행합니다. [소개 원본](index.html)을 직접 수정할 수 있습니다. 일정 체험과 3D 화면은 원본을 편집한 다음 아래 명령으로 새 사본을 만듭니다.

```sh
python -m examples.sky_signal --html docs/sky-signal.html
python scripts/build_simulator.py
python scripts/build_simulator.py --check
python scripts/prepare_pages.py
python scripts/serve.py --no-browser --port 8123
```

- [소개](http://127.0.0.1:8123/docs/index.html) → [일정표](http://127.0.0.1:8123/docs/sky-signal.html) → [3D 데모](http://127.0.0.1:8123/docs/simulator.html) 순서로 엽니다. 서버가 다른 포트를 출력하면 실제 포트를 사용합니다.
- 체험의 원본은 [Python 예제](../examples/sky_signal.py)와 [화면 템플릿](../examples/sky_signal.html.in)입니다. 생성한 HTML은 파일로도 열 수 있습니다.
- 3D 화면의 원본은 [루트 HTML](../swarm_3d_simulator.html)입니다. 브라우저에서 모듈을 불러오려면 HTTP 서버가 필요합니다.
- 3D 화면의 오프라인 캐시는 [서비스 워커 원본](../sdacs-sw.js)과 [매니페스트](../manifest.webmanifest)를 사용합니다. 빌드 과정에서 두 파일도 동기화합니다.
- 일정 체험에는 `?plan=0`, `?plan=1`, `?plan=2`로 세 가지 일정을 지정할 수 있습니다. 소개와 일정 페이지의 언어는 `?lang=ko` 또는 `?lang=en`으로 바꿉니다.
- [Pages 워크플로](../.github/workflows/deploy-pages.yml)는 `main`의 관련 파일이 갱신되면 3D 사본과 Three.js, [이전 주소](../scripts/prepare_pages.py)를 준비해 이 폴더를 배포합니다. [배포 절차](../deployment/README.md)를 참조하세요.

이 폴더는 공개됩니다. 실제 업체 일정표나 관찰 일지, 내부 로그를 넣지 마세요.

## 라이선스

MIT © 2026 Jang Sunwoo
