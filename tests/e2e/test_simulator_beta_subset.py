"""TRANSCENDENCE Phase 205 — Beta API 부분 검증 E2E.

beta 등급 API 중 핵심 그룹(Copilot · 적대 · C-UAS · WindField · PQC)을
실제 호출해 인터페이스 안정성 + 기본 응답 형태를 확인한다.
mock과 달리 beta는 "기능이 동작한다"를 보장해야 한다.
"""
from __future__ import annotations

import pytest


@pytest.fixture(scope="module")
def page(page):
    return page[0]


def test_beta_copilot_plan_returns_structured_response(page):
    r = page.evaluate("""(() => {
        const p = window._sdacs.copilotPlan('NFZ 100m 반경 주입하고 30초 후 해제');
        return { hasSteps: Array.isArray(p && p.steps), promptLen: (p && p.prompt || '').length };
    })()""")
    assert r["hasSteps"] is True
    assert r["promptLen"] > 0


def test_beta_adversarial_policies_listed_and_spawnable(page):
    r = page.evaluate("""(() => {
        const policies = window._sdacs.adversarialPolicies;
        const ok = Array.isArray(policies) && policies.length > 0;
        let spawned = null;
        if (ok) {
            spawned = window._sdacs.spawnAdversarial(policies[0]);
            window._sdacs.clearAdversarial();
        }
        return { policies, ok, spawned };
    })()""")
    assert r["ok"] is True
    assert isinstance(r["policies"], list) and len(r["policies"]) >= 1
    # spawnAdversarial returns adversarial drone id or count
    assert r["spawned"] is not None


def test_beta_cuas_lifecycle(page):
    r = page.evaluate("""(() => {
        const api = window._sdacs;
        api.enableCuas(true);
        const enabled = api.cuasEnabled;
        const modes = api.cuasModes;
        if (modes && modes.length) api.setCuasMode(modes[0]);
        const mode = api.cuasMode;
        api.enableCuas(false);
        return { enabled, modes, mode, disabled: api.cuasEnabled === false };
    })()""")
    assert r["enabled"] is True
    assert isinstance(r["modes"], list) and len(r["modes"]) >= 1
    assert r["mode"] in r["modes"]
    assert r["disabled"] is True


def test_beta_wind_field_toggle(page):
    r = page.evaluate("""(() => {
        const api = window._sdacs;
        const on = api.enableWindField(true);
        const off = api.enableWindField(false);
        return { on, off };
    })()""")
    assert r["on"] is True
    assert r["off"] is False


def test_beta_apis_all_classified_beta(page):
    """검증 대상 5종이 실제 beta 분류인지 확인 (회귀 방지)."""
    # enableWindField 는 Phase 211-220 격상 (2026-07-02) 으로 production —
    # beta 표본을 잔류 beta API (utmFederationAdd) 로 교체
    r = page.evaluate("""(() => ({
        copilot: window._sdacs.apiMaturity('copilotPlan'),
        adv: window._sdacs.apiMaturity('spawnAdversarial'),
        cuas: window._sdacs.apiMaturity('enableCuas'),
        utm: window._sdacs.apiMaturity('utmFederationAdd'),
        pqc: window._sdacs.apiMaturity('enablePqc'),
    }))()""")
    for name, level in r.items():
        assert level == "beta", f"{name} 분류가 beta 아님: {level}"
