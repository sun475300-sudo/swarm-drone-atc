"""Protect the ordered catalogue and the public document bookmarks."""
from __future__ import annotations

import re
from collections import Counter
from urllib.parse import unquote
from xml.etree import ElementTree

import pytest

from scripts.prepare_pages import ALIASES, DOCS, prepare_aliases
from scripts.repository_index import render


def test_each_tracked_file_has_one_catalogue_link_in_natural_order():
    files = {
        "README.md", "docs/index.html", "docs/archive/old.md", "docs/validation/notes.md",
        "simulation/phase10.py", "simulation/phase2.py", "docs/멋진 문서 (#1).md",
    }
    pages = render(files)
    paths = [
        unquote(link)
        for body in pages.values()
        for link in re.findall(r"^- \[`.+?`\]\(\.\./\.\./(.+?)\)$", body, re.M)
    ]
    expected = files | {f"docs/repository/{page}" for page in pages}
    assert Counter(paths) == Counter(expected)
    assert paths.index("simulation/phase2.py") < paths.index("simulation/phase10.py")
    assert "old.md" in pages["10-archive.md"]
    assert "notes.md" in pages["05-validation.md"]
    with pytest.raises(ValueError, match="new root"):
        render({"unassigned_folder/file.py"})


def test_previous_pages_urls_still_serve_their_source(tmp_path):
    prepare_aliases(DOCS)
    for src in set(ALIASES.values()):
        path = tmp_path / src
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(src, encoding="utf-8")
    prepare_aliases(tmp_path)
    assert all(not (tmp_path / url).exists() for url in ALIASES)
    prepare_aliases(tmp_path, publish=True)
    prepare_aliases(tmp_path, publish=True)
    for url, src in ALIASES.items():
        assert (tmp_path / url).read_bytes() == (tmp_path / src).read_bytes()
    (tmp_path / "scenarios.html").write_text("edited", encoding="utf-8")
    with pytest.raises(FileExistsError):
        prepare_aliases(tmp_path, publish=True)


def test_sitemap_targets_canonical_pages():
    sitemap = ElementTree.parse(DOCS / "sitemap.xml")
    pages = set()
    for element in sitemap.findall(".//{*}loc"):
        prefix = "https://sun475300-sudo.github.io/swarm-drone-atc/"
        assert element.text and element.text.startswith(prefix)
        path = element.text.removeprefix(prefix) or "index.html"
        assert path not in ALIASES and (DOCS / path).is_file()
        pages.add(path)
    assert {"index.html", "simulator.html", "sky-signal.html"} <= pages
