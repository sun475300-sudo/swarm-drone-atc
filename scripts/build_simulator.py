"""Sync the browser sources to Pages and optionally build a standalone directory."""

from __future__ import annotations

import argparse
import filecmp
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "swarm_3d_simulator.html"
DEFAULT_DIST = ROOT / "build" / "simulator"
INDEX = """<!doctype html>
<html lang="ko">
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="0; url=simulator.html">
  <title>SDACS Simulator</title>
</head>
<body>
  <a href="simulator.html">Open SDACS Simulator</a>
</body>
</html>
"""


def source_map() -> dict[str, Path]:
    """The same browser entry points and local dependencies ship in both outputs."""
    paths = {
        "simulator.html": SOURCE,
        SOURCE.name: SOURCE,
        "maritime_detection_simulator.html": ROOT / "maritime_detection_simulator.html",
        "manifest.webmanifest": ROOT / "manifest.webmanifest",
        "sdacs-sw.js": ROOT / "sdacs-sw.js",
        "vendor/three/three.module.js": ROOT / "vendor/three/three.module.js",
        "vendor/three/addons/controls/OrbitControls.js": ROOT / "vendor/three/addons/controls/OrbitControls.js",
    }
    for src in paths.values():
        if not src.is_file():
            raise FileNotFoundError(f"missing simulator source: {src}")
    text = SOURCE.read_text(encoding="utf-8")
    for token in ('<script type="importmap">', "vendor/three/three.module.js", "window._sdacs"):
        if token not in text:
            raise RuntimeError(f"canonical simulator failed sanity check: missing {token}")
    return paths


def display(path: Path) -> str:
    return str(path.relative_to(ROOT) if path.is_relative_to(ROOT) else path)


def sync(folder: Path, sources: dict[str, Path], *, check: bool, standalone: bool) -> None:
    """A check must never generate files or replace a stale publication."""
    mismatches = []
    for name, src in sources.items():
        dst = folder / name
        if check:
            if not dst.is_file() or not filecmp.cmp(src, dst, shallow=False):
                mismatches.append(dst)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    if standalone:
        index = folder / "index.html"
        if check:
            if not index.is_file() or index.read_text(encoding="utf-8") != INDEX:
                mismatches.append(index)
        else:
            index.write_text(INDEX, encoding="utf-8", newline="\n")
    if mismatches:
        details = "\n".join(f"  - {display(path)}" for path in mismatches)
        raise RuntimeError(f"simulator build outputs are stale or missing:\n{details}")
    print(f"{'Verified' if check else 'Synced'} {display(folder)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, help="standalone directory (default: build/simulator)")
    parser.add_argument("--sync-only", action="store_true", help="only process tracked Pages files")
    parser.add_argument("--check", action="store_true", help="compare without writing files")
    args = parser.parse_args()

    docs = ROOT / "docs"
    dist = (ROOT / (args.dist or DEFAULT_DIST)).resolve()
    if not args.sync_only and dist in {ROOT.resolve(), docs.resolve()}:
        parser.error("--dist must not overwrite source files or the Pages home page")
    sources = source_map()
    sync(docs, sources, check=args.check, standalone=False)
    # Fresh checkouts have no generated build. An explicit --dist is always required to exist on check.
    if not args.sync_only:
        if args.check and args.dist is None and not dist.exists():
            print("No standalone build yet. Run scripts/build_simulator.py to generate it.")
        else:
            sync(dist, sources, check=args.check, standalone=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
