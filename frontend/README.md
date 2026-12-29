# React 관리 화면

FastAPI 서버에 연결해 공역 상태를 확인하고 시나리오 실행을 요청합니다. [계정과 권한](../docs/user_manual.md#대시보드와-웹-api) · [프로젝트 문서](../docs/README.md)

## 기능

- **로그인** — `POST /auth/token`으로 토큰을 받고 계정 역할을 표시합니다. 데모 계정은 `admin`, `operator`, `viewer`입니다.
- **서버 상태** — `GET /health`로 버전과 상태를 확인합니다.
- **시나리오 실행** — `GET /api/scenarios`로 목록을 가져옵니다. `operator` 이상은 `POST /api/scenarios/{id}/run`으로 실행을 요청할 수 있습니다. 받은 `run_id`로 `GET /api/runs/{run_id}`를 반복 조회해 결과를 표시합니다.
- **공역 스냅샷** — `GET /api/airspace/snapshot` 2초 폴링 (드론 수·충돌 경고)
- **실시간 텔레메트리** — `WS /ws/telemetry` 이벤트 피드

## 개발 실행

두 터미널 모두 저장소 최상위 폴더에서 시작하세요. 첫 터미널에서는 [Python 가상 환경](../docs/user_manual.md#설치)을 활성화하고 API 서버를 실행합니다.

```bash
python -m pip install -e ".[api]"
python main.py api
```

두 번째 터미널에서 관리 화면을 실행한 뒤 [로컬 화면](http://localhost:3000)을 여세요.

```bash
cd frontend
pnpm install
pnpm run dev
```

[Vite 설정](vite.config.js)은 `/api`, `/auth`, `/health`, `/ws` 요청을 기본적으로 `http://localhost:8000`에 전달합니다. 서버 주소가 다르면 관리 화면을 시작하기 전에 `VITE_API_TARGET`을 지정하세요.

## 빌드와 테스트

`frontend/`에서 실행합니다.

```bash
pnpm run build      # dist/ 정적 번들
pnpm run preview    # 빌드 산출물 미리보기
pnpm test           # vitest (api 클라이언트 단위 테스트)
```

## 구성

| 파일 | 역할 |
|---|---|
| `src/api.js` | FastAPI 클라이언트 + JWT 세션 + 응답 봉투 정규화 |
| `src/App.jsx` | 인증 게이트 (로그인 ↔ 대시보드) |
| `src/components/Dashboard.jsx` | 패널 레이아웃 |
| `src/components/Login.jsx` | 자격증명 → JWT |
| `src/components/ScenarioList.jsx` | 시나리오 실행 + run 폴링 |
| `src/components/SnapshotPanel.jsx` | 공역 스냅샷 폴링 |
| `src/components/TelemetryFeed.jsx` | WebSocket 텔레메트리 |
| `src/components/HealthBadge.jsx` | 백엔드 헬스 |

## 보안 참고

데모 화면은 JWT를 `localStorage`에 저장합니다. 스크립트 삽입 공격(XSS)으로 토큰이 노출될 수 있습니다. 운영 환경에 적용하기 전에는 `HttpOnly` 쿠키와 CSRF 토큰 사용을 검토하세요.
