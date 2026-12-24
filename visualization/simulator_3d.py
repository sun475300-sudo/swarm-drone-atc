"""
군집드론 공역통제 자동화 시스템 — 3D 실시간 시각화 시뮬레이터
=============================================================
실행:  python visualization/simulator_3d.py
브라우저: http://localhost:8050

구성:
  - _domain.py        : SimState (SwarmSimulator + 화면용 지표)
  - _engine.py        : 시뮬레이션을 실시간으로 진행하는 루프
  - _scene_traces.py  : 3D 장면
  - _callbacks.py     : Dash 콜백
  - _layout.py        : 화면 배치
"""

from __future__ import annotations

import os
import sys
import threading

# 프로젝트 루트를 Python 경로에 추가
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import dash

from visualization._callbacks import register_callbacks
from visualization._domain import SimState
from visualization._engine import _sim_loop
from visualization._layout import make_layout

# -- 전역 시뮬레이션 인스턴스 --
SIM = SimState()
SIM.reset(30)

# -- Dash 앱 생성 --
app = dash.Dash(
    __name__,
    title="군집드론 공역통제 3D 시뮬레이터",
    update_title=None,
)
# Dash 기본 부품(목록, 체크 상자, 눈금)의 밝은 배경용 글자색을 어두운 화면에 맞춘다
app.index_string = app.index_string.replace("</head>", """<style>:root{
--Dash-Text-Primary:#c9d1d9;--Dash-Text-Strong:#f0f6fc;--Dash-Text-Weak:#8b949e;--Dash-Text-Disabled:#6e7681;
--Dash-Fill-Inverse-Strong:#161b22;--Dash-Fill-Interactive-Weak:#21262d;--Dash-Stroke-Strong:#6e7681;
--Dash-Stroke-Weak:#30363d;--Dash-Fill-Primary-Hover:#21262d;--Dash-Fill-Primary-Active:#30363d}</style></head>""")
app.layout = make_layout(SIM)
register_callbacks(app, SIM)

# -- 진입점 --
if __name__ == "__main__":
    SIM.reset(30)

    bg = threading.Thread(target=_sim_loop, args=(SIM,), daemon=True)
    bg.start()

    print("=" * 60)
    print("  3D Simulator starting...")
    print("  Browser: http://localhost:8050")
    print("=" * 60)
    print("  Press [Start] button to begin simulation.")
    print("=" * 60)

    app.run(debug=False, host="127.0.0.1", port=8050)
