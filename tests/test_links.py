"""문서와 웹 페이지의 상대 링크, 인쇄된 QR 주소, Docker 경로가 실제 파일을 가리키는지 확인한다."""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
SITE = "https://sun475300-sudo.github.io/swarm-drone-atc/"
SKIP = {"node_modules", ".git", ".venv", "build", "dist", "dist-desktop", ".claude"}

PAGES = sorted(
    path for pattern in ("*.md", "*.html") for path in ROOT.rglob(pattern)
    if not SKIP.intersection(path.relative_to(ROOT).parts)
)


def _links(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        text = re.sub(r"<script\b.*?</script>", "", text, flags=re.S)
        return re.findall(r'\b(?:href|src)="([^"]+)"', text)
    text = re.sub(r"```.*?```", "", text, flags=re.S)
    return re.findall(r"\]\(<?([^)\s>]+)", text) + re.findall(r"^\[[^\]]+\]:\s*(\S+)", text, re.M)


@pytest.mark.parametrize("path", PAGES, ids=lambda p: str(p.relative_to(ROOT)))
def test_relative_links_exist(path: Path) -> None:
    missing = []
    for link in _links(path):
        target = unquote(link.split("#")[0].split("?")[0])
        if not target or re.match(r"[a-z][a-z0-9+.-]*:", target) or target.startswith(("//", "{", "$")):
            continue
        if not (path.parent / target).exists():
            missing.append(link)
    assert not missing


def test_sitemap_pages_exist() -> None:
    locs = [e.text or "" for e in ElementTree.parse(DOCS / "sitemap.xml").findall(".//{*}loc")]
    assert locs
    assert all((DOCS / (loc.removeprefix(SITE) or "index.html")).is_file() for loc in locs)


def test_printed_qr_addresses_still_open() -> None:
    """2026년 4월 발표 때 인쇄한 QR 코드가 가리키는 주소."""
    for name in ("index.html", "go.html", "swarm_3d_simulator.html", "swarm_3d_simulator_v2.html",
                 "report/SDACS_Final_Report_v6.docx"):
        assert (DOCS / name).is_file(), name


def test_reproduction_image_builds_from_repository_root() -> None:
    compose = ROOT / "docker" / "docker-compose.reproducible.yml"
    service, = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"].values()
    context = (compose.parent / service["build"]["context"]).resolve()
    assert context == ROOT
    assert (context / service["build"]["dockerfile"]).is_file()
