"""GENESIS Phase 381 — 시뮬레이터 교육 튜토리얼 E2E.

5단계(ATC·TAC·UTM·APF·Maturity) 결정적 진행 검증.
"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="module")
def page(page):
    return page[0]


def test_tutorial_api_exposed_and_production(page):
    keys = page.evaluate("Object.keys(window._sdacs)")
    for k in ("tutorialStart", "tutorialNext", "tutorialStatus"):
        assert k in keys
    levels = page.evaluate("""({
        s: window._sdacs.apiMaturity('tutorialStart'),
        n: window._sdacs.apiMaturity('tutorialNext'),
        q: window._sdacs.apiMaturity('tutorialStatus'),
    })""")
    assert all(v == "production" for v in levels.values())


def test_tutorial_complete_five_steps(page):
    r = page.evaluate("""(() => {
        const api = window._sdacs;
        api.startSim();
        const start = api.tutorialStart();
        const log = [];
        let cur = start;
        for (let i = 0; i < start.totalSteps + 1; i++) {
            const n = api.tutorialNext();
            log.push(n);
            if (n && n.done) break;
        }
        return { start, final: log[log.length - 1], status: api.tutorialStatus() };
    })()""")
    assert r["start"]["totalSteps"] == 5
    assert r["final"]["done"] is True
    assert len(r["final"]["log"]) == 5
    # 모든 단계가 성공 종료 (verify 함수 결과)
    assert all(s["ok"] for s in r["final"]["log"]), r["final"]["log"]
    assert r["status"]["active"] is False
    assert r["status"]["step"] == 5
