"""충돌·근접·충돌위험 기록이 화면 프레임 수에 따라 부풀지 않는지 확인한다."""
from __future__ import annotations


def test_incidents_are_counted_per_encounter_not_per_frame(page):
    pg, _ = page
    # 화면을 그리지 않으면 초당 약 60번 계산하므로 프레임마다 세는 오류가 바로 드러난다.
    pg.evaluate("() => { _sdacs.renderer.render = () => {}; _sdacs.startSim(); }")
    pg.wait_for_function("_sdacs.simTime >= 8", timeout=60000)
    stats = pg.evaluate("_sdacs.stats")
    # 옆 기체와 8m 떨어진 착륙장에서 이륙하는 것은 충돌(5m 미만)이 아니다.
    assert stats["collisions"] == 0, stats
    assert stats["conflicts"] < 50, stats
