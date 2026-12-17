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


def test_rebuild_standalone_from_tracked_sources(tmp_path, monkeypatch):
    from scripts import build_simulator as build

    sources = build.source_map()
    # A clean checkout contains only the public mirror, never the standalone build.
    build.sync(DOCS, sources, check=True, standalone=False)
    dist = tmp_path / "external export"
    assert build.display(dist)
    build.sync(dist, sources, check=False, standalone=True)
    build.sync(dist, sources, check=True, standalone=True)
    assert {p.relative_to(dist).as_posix() for p in dist.rglob("*") if p.is_file()} == set(sources) | {"index.html"}
    for name in ["index.html", "maritime_detection_simulator.html", "vendor/three/three.module.js"]:
        target = dist / name
        original = target.read_bytes()
        target.write_bytes(b"stale")
        with pytest.raises(RuntimeError, match="stale or missing"):
            build.sync(dist, sources, check=True, standalone=True)
        assert target.read_bytes() == b"stale"
        target.write_bytes(original)
    monkeypatch.setattr("sys.argv", ["build_simulator.py", "--dist", str(DOCS)])
    with pytest.raises(SystemExit) as exc:
        build.main()
    assert exc.value.code == 2


@pytest.mark.parametrize("profile", ["gpu", "reproducible"])
def test_optional_docker_profiles_use_repository_root(profile):
    import yaml

    root = DOCS.parent
    compose = root / "docker" / f"docker-compose.{profile}.yml"
    services = yaml.safe_load(compose.read_text(encoding="utf-8"))["services"]
    service, = services.values()
    build = service["build"]
    context = (compose.parent / build["context"]).resolve()
    assert context == root
    assert (context / build["dockerfile"]).is_file()
    if profile == "reproducible":
        sources = {mount.split(":")[1]: mount.split(":")[0] for mount in service["volumes"]}
        assert (compose.parent / sources["/app"]).resolve() == root
        assert (compose.parent / sources["/app/results"]).resolve() == root / "results"


def test_clean_checkout_checks_tracked_pages_and_requires_explicit_output(tmp_path, monkeypatch):
    from scripts import build_simulator as build

    dist = tmp_path / "standalone"
    monkeypatch.setattr(build, "DEFAULT_DIST", dist)
    monkeypatch.setattr("sys.argv", ["build_simulator.py", "--check"])
    assert build.main() == 0
    assert not dist.exists()
    monkeypatch.setattr("sys.argv", ["build_simulator.py", "--check", "--dist", str(dist)])
    with pytest.raises(RuntimeError, match="stale or missing"):
        build.main()
    assert not dist.exists()
