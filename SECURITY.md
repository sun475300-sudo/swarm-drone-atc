# 보안

`main` 브랜치만 관리합니다. 학교 연구 과제이며 상용 운영을 보증하지 않습니다.

취약점을 찾으셨다면 공개 이슈 대신 **sun475300@gmail.com**으로 재현 방법과 영향 범위를 보내 주세요.
7일 안에 받았다고 알리고, 수정이 `main`에 반영된 뒤 공개합니다.

If you find a vulnerability, please email **sun475300@gmail.com** with steps to reproduce instead of opening a public
issue. We acknowledge reports within 7 days and disclose after a fix is on `main`.

## 알려진 한계

- 대시보드(`main.py visualize`)와 위치 전송 브리지(`simulation/ws_bridge.py`)에는 로그인이 없습니다. 기본값인
  `127.0.0.1`에서만 쓰세요.
- 웹 API는 `SDACS_PROD=1`이 아니면 공개된 기본 비밀번호를 씁니다.
- React 관리 화면은 로그인 토큰을 브라우저 저장소에 보관합니다.
- 실기체 연결(`src/hardware/`)은 지상 관제와의 연결을 암호화하거나 인증하지 않습니다.
