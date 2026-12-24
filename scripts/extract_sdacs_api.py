#!/usr/bin/env python3
"""브라우저 시뮬레이터가 공개하는 window._sdacs 목록을 읽어 docs/SDACS_API.md를 만든다.

사용법:
    python scripts/extract_sdacs_api.py            # 문서 다시 만들기
    python scripts/extract_sdacs_api.py --check    # 문서가 실제 목록과 다르면 종료 코드 1

준비: pip install playwright && playwright install chromium
"""
from __future__ import annotations

import argparse
import functools
import http.server
import sys
import threading
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"
API_MD = DOCS / "SDACS_API.md"

HEADER = """# 브라우저 시뮬레이터 API (`window._sdacs`)

[3D 시뮬레이터](simulator.html)를 연 뒤 브라우저 콘솔이나 자동화 스크립트에서 쓰는 함수와 값입니다.
이 문서는 `scripts/extract_sdacs_api.py`가 실제 페이지를 읽어 만듭니다. 직접 고치지 마세요.

```js
_sdacs.startSim();                                     // 시작
const id = _sdacs.selectDrone(0);                      // 첫 기체 선택
_sdacs.atcCommand(id, 'HOLD');                         // 정지 명령
_sdacs.injectDynamicNFZ(0, 0, 200, 30);                // 반경 200m 비행금지구역을 30초 동안 추가
_sdacs.stats;                                          // 충돌·근접·충돌위험 기록 수
```

| 단계 | 개수 | 뜻 |
|---|---:|---|
| production | {production} | 실제 계산을 하고 회귀 테스트로 확인하는 항목 |
| beta | {beta} | 동작하지만 단순화된 모델이거나 외부 연동 검증이 남은 항목 |

| 종류 | 이름 | 단계 |
|---|---|---|
"""


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


def extract_live() -> list[dict[str, str]]:
    """헤드리스 브라우저로 페이지를 열어 이름·종류·단계를 읽는다."""
    from playwright.sync_api import sync_playwright

    handler = functools.partial(_QuietHandler, directory=str(DOCS))
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as httpd, sync_playwright() as p:
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(f"http://127.0.0.1:{httpd.server_port}/simulator.html", wait_until="load", timeout=60000)
        page.wait_for_function("() => window._sdacs", timeout=30000)
        apis = page.evaluate(
            """() => Object.entries(Object.getOwnPropertyDescriptors(window._sdacs)).map(([name, d]) => ({
                name,
                kind: typeof d.value === 'function' ? '함수' : d.set ? '값(변경 가능)' : '값',
                level: window._sdacs.apiMaturity(name),
            }))"""
        )
        browser.close()
        httpd.shutdown()
    return sorted(apis, key=lambda api: api["name"].lower())


def render(apis: list[dict[str, str]]) -> str:
    counts = {level: sum(api["level"] == level for api in apis) for level in ("production", "beta")}
    header = HEADER.replace("{production}", str(counts["production"])).replace("{beta}", str(counts["beta"]))
    return header + "".join(f"| {api['kind']} | `{api['name']}` | {api['level']} |\n" for api in apis)


def main() -> int:
    parser = argparse.ArgumentParser(description="브라우저 시뮬레이터 API 문서 생성")
    parser.add_argument("--check", action="store_true", help="파일을 쓰지 않고 문서와 실제 목록을 비교")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    text = render(extract_live())
    if args.check:
        if API_MD.read_text(encoding="utf-8") != text:
            print("SDACS_API.md가 실제 목록과 다릅니다. python scripts/extract_sdacs_api.py로 다시 만드세요.")
            return 1
        print("SDACS_API.md가 실제 목록과 같습니다.")
        return 0
    API_MD.write_text(text, encoding="utf-8", newline="\n")
    print(f"{API_MD.name} 생성")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
