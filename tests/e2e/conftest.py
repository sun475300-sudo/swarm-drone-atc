"""브라우저 테스트 공용 픽스처. docs/를 HTTP로 제공하고 시뮬레이터 페이지를 연다."""
from __future__ import annotations

import functools
import http.server
import threading
from pathlib import Path

import pytest

DOCS = Path(__file__).resolve().parents[2] / "docs"


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args) -> None:
        pass


@pytest.fixture(scope="session")
def http_server():
    handler = functools.partial(_QuietHandler, directory=str(DOCS))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{httpd.server_port}"
    httpd.shutdown()
    httpd.server_close()


@pytest.fixture(scope="module")
def page(http_server, request):
    """(페이지, 자바스크립트 오류 목록)을 돌려준다.

    테스트 모듈에서 바꿀 수 있는 값
      PAGE      열 파일 (기본 simulator.html)
      WAIT_FOR  지정하면 모의 비행을 시작하고 이 조건이 참이 될 때까지 기다린다
    """
    name = getattr(request.module, "PAGE", "simulator.html")
    wait_for = getattr(request.module, "WAIT_FOR", None)
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        pg = browser.new_page(viewport={"width": 1400, "height": 900})
        errors: list[str] = []
        pg.on("pageerror", lambda exc: errors.append(str(exc)))
        pg.goto(f"{http_server}/{name}", wait_until="networkidle", timeout=30000)
        if name == "simulator.html":
            pg.wait_for_function("window._sdacs && window._sdacs.droneCount > 0", timeout=20000)
            if wait_for:
                pg.evaluate("window._sdacs.startSim()")
        else:
            pg.wait_for_function("window._mds && Object.keys(window._mds).length > 0", timeout=20000)
        if wait_for:
            pg.wait_for_function(wait_for, timeout=45000)
        pg.wait_for_timeout(500)
        yield pg, errors
        browser.close()
