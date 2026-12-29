# 배포

## 공개 사이트

GitHub Pages가 `main` 브랜치의 `docs/` 폴더를 그대로 공개합니다. 별도의 빌드 단계는 없습니다.

```sh
python scripts/serve.py --no-browser          # http://127.0.0.1:8123 에서 확인
python -m pytest tests/test_links.py --no-cov  # 깨진 링크 확인
git push origin main
```

- 인쇄물 QR 코드에 쓴 주소 `/`, `/go.html`, `/swarm_3d_simulator.html`, `/swarm_3d_simulator_v2.html`,
  `/report/SDACS_Final_Report_v6.docx`는 지우지 않습니다.
- 일정 체험 화면은 `python -m examples.sky_signal --html docs/sky-signal.html`로 다시 만듭니다.
- `docs/`에 넣은 파일은 모두 공개됩니다. 업체 일정표, 관찰 일지, 내부 로그를 넣지 마세요.

## 데스크톱 앱

Electron 앱은 `docs/`의 두 시뮬레이터를 담습니다. Node.js 22.12 이상과 pnpm을 준비하세요. 저장소 루트에서 대상 운영체제에 맞는 명령을 실행합니다.

```sh
pnpm install
pnpm start                 # 개발 실행
pnpm run dist:win          # Windows 설치형·포터블 (Windows에서)
pnpm run dist:mac          # macOS DMG (macOS에서)
pnpm run dist:linux        # Linux AppImage (Linux에서)
```

pnpm에서 `ERR_PNPM_IGNORED_BUILDS`가 나오면 설치가 멈춘 패키지를 확인하세요. `pnpm approve-builds`에서 검토한 패키지만 선택하고 `pnpm install`을 다시 실행하세요. 브라우저 검사만 할 때는 [별도 절차](validation/run-report.md#브라우저-검사)를 이용하세요.

결과는 `dist-desktop/`에 생깁니다. Windows에서 Python 대시보드까지 넣으려면
`.\scripts\build_desktop.ps1 -IncludePython`을 실행합니다.

## 새 버전 발행

1. `package.json`, `pyproject.toml`, `api/fastapi_server.py`, `CITATION.cff`, `.zenodo.json`의 버전을 맞춥니다.
2. [CHANGELOG.md](../CHANGELOG.md)에 바뀐 점을 적고 `main`의 CI가 통과했는지 확인합니다.
3. 태그를 올립니다. [데스크톱 빌드](../.github/workflows/desktop-build.yml)가 세 운영체제에서 빌드하고 **바로 공개 릴리스를 만듭니다.**

```sh
git tag -a v1.6.0 -m "SDACS v1.6.0"
git push origin v1.6.0
```

발행 뒤에는 각 운영체제에서 내려받아 설치와 3D 화면 표시를 확인합니다. Windows 빌드는 서명하지 않아 SmartScreen 경고가 나오고,
macOS는 공증하지 않아 처음 실행할 때 마우스 오른쪽 버튼으로 열어야 합니다. AppImage가 FUSE 오류로 실행되지 않으면
`--appimage-extract-and-run`을 붙입니다.

문제가 생기면 릴리스를 삭제하고 태그를 지운 뒤 새 버전 번호로 다시 발행합니다. 같은 번호를 다시 쓰지 않습니다.
