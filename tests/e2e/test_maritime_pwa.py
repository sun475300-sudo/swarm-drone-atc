"""해양 시뮬레이터 PWA + 모바일 viewport 스모크 (자체 피드백 라운드 추가)."""
from __future__ import annotations

PAGE = "maritime_detection_simulator.html"


def test_maritime_viewport_fit_cover(page):
    pg, _ = page
    r = pg.evaluate("document.querySelector('meta[name=\"viewport\"]').content")
    assert "viewport-fit=cover" in r, f"viewport-fit=cover missing: {r}"
    assert "user-scalable=no" in r


def test_maritime_theme_color(page):
    pg, _ = page
    r = pg.evaluate("document.querySelector('meta[name=\"theme-color\"]')?.content")
    assert r == "#02060d", f"theme-color mismatch: {r}"


def test_maritime_manifest_link(page):
    pg, _ = page
    r = pg.evaluate("document.querySelector('link[rel=\"manifest\"]')?.href || ''")
    assert "manifest" in r


def test_maritime_apple_mobile_meta(page):
    pg, _ = page
    r = pg.evaluate("""
        () => ({
            cap: document.querySelector('meta[name="apple-mobile-web-app-capable"]')?.content,
            status: document.querySelector('meta[name="apple-mobile-web-app-status-bar-style"]')?.content,
        })
    """)
    assert r["cap"] == "yes"
    assert r["status"] == "black-translucent"


def test_maritime_serves_manifest(page, http_server):
    pg, _ = page
    r = pg.evaluate(f"""
        async () => {{
            const resp = await fetch('{http_server}/manifest.webmanifest');
            if (!resp.ok) return {{ ok: false }};
            const j = await resp.json();
            return {{ ok: true, name: j.name, shortcuts: j.shortcuts?.length || 0 }};
        }}
    """)
    assert r["ok"]
    assert r["name"].startswith("SDACS")
    assert r["shortcuts"] == 2, f"manifest shortcuts must contain ATC + Maritime: {r}"


def test_maritime_no_js_errors(page):
    pg, errors = page
    benign = ["favicon", "WebGPU", "DevTools", "ws_bridge", "WebSocket",
              "ERR_CERT", "ERR_CONNECTION", "fonts.googleapis", "AudioContext"]
    blocking = [e for e in errors if not any(m in e for m in benign)]
    assert not blocking, f"JS errors: {blocking}"
