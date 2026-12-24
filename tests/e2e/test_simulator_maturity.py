"""_sdacs API의 검증 단계(production/beta) 분류 테스트."""
from __future__ import annotations

PLACEHOLDERS = ("rlhfFeedback", "qkdExchangeKey", "petaflop101Activate", "p200UnityAchieved")


def test_classification(page):
    pg, _ = page
    levels = pg.evaluate("""names => names.map(name => window._sdacs.apiMaturity(name))""",
                         ["atcCommand", "missionAdd", "injectFault", "startSim", "copilotPlan", "enableCuas"])
    assert levels == ["production"] * 4 + ["beta"] * 2


def test_report_counts_every_api_once(page):
    pg, _ = page
    report = pg.evaluate("window._sdacs.maturityReport()")
    names = pg.evaluate("Object.keys(window._sdacs)")
    assert report["total"] == sum(report["counts"].values()) == len(names) - 2  # 분류 함수 2개 제외
    assert set(report["counts"]) == {"production", "beta"}


def test_placeholder_apis_are_not_exposed(page):
    """계산 없이 고정값만 돌려주던 항목이 다시 들어오지 않아야 한다."""
    pg, _ = page
    names = set(pg.evaluate("Object.keys(window._sdacs)"))
    assert not names.intersection(PLACEHOLDERS)
