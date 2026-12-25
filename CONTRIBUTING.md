# 기여 방법

```sh
git clone https://github.com/sun475300-sudo/swarm-drone-atc.git
cd swarm-drone-atc
python -m pip install -e ".[dev]"
python main.py simulate --duration 30 --drones 20
```

1. 큰 변경은 이슈로 먼저 알려 주세요.
2. 버그는 그 버그를 재현하는 시험부터 추가합니다. 시험은 규칙을 다시 적지 말고 실제 코드를 실행해야 합니다.
3. 아래 검사를 통과한 뒤 Pull Request를 만듭니다. 무엇을 왜 바꿨는지와 확인한 방법을 적어 주세요.

```sh
ruff check src/ simulation/ --select=E9,F63,F7,F82,W,I
mypy src/
pytest tests/ --ignore=tests/e2e
```

브라우저 화면(`docs/*.html`)을 고쳤다면 `npm install`, `npm run pw:install` 뒤에 `npm run test-server`를 켜고
다른 터미널에서 `npm run smoke`를 실행하세요. [전체 검사 목록](.github/workflows/)도 참고하세요.

## 약속

- 커밋 제목은 `<종류>: <설명>`으로 씁니다. 종류는 `feat`, `fix`, `refactor`, `docs`, `test`, `chore`, `perf`, `ci`입니다.
- 무작위 값은 `np.random.default_rng(seed)`만 씁니다.
- 문서에 적는 수치에는 실행 명령, 시드, 날짜를 함께 남깁니다. 측정하지 않은 값은 적지 않습니다.
- 비밀번호, API 키, `.env` 파일을 커밋하지 않습니다. 보안 문제는 [SECURITY.md](SECURITY.md)를 따릅니다.
- `main`에 바로 합칠 수 있는 작은 단위로 작업하고, 합친 브랜치는 지웁니다.

기여한 내용은 [MIT 라이선스](LICENSE)로 공개됩니다.
