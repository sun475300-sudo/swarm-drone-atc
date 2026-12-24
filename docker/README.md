# Docker로 실행하기

저장소 루트에서 실행합니다.

```bash
docker compose up --build                 # 3D 대시보드 → http://localhost:8050
docker compose run --rm sdacs python main.py simulate --duration 60
docker compose run --rm sdacs python main.py scenario route_conflict
docker compose run --rm sdacs python main.py monte-carlo --mode quick
```

- `config/`는 읽기 전용, `results/`는 쓰기 가능으로 연결합니다. 설정을 바꾼 뒤에는 컨테이너를 다시 시작하세요.
- 8050 포트는 실행한 컴퓨터에서만 열립니다. 대시보드에는 로그인이 없으므로 다른 기기에 공개하려면
  접근 제한을 먼저 갖춘 뒤 `docker-compose.yaml`의 포트를 바꾸세요.
- 결과 저장이 거부되면 호스트의 `results/`를 UID 1000이 쓸 수 있는지 확인하세요.

벤치마크 재현 이미지는 [docs/REPRODUCIBILITY.md](../docs/REPRODUCIBILITY.md)를 참고하세요.

```bash
docker compose -f docker/docker-compose.reproducible.yml run --rm sdacs-repro \
    scripts/reproduce/run_one.sh 01_corridor_crossing sdacs_hybrid 42
```
