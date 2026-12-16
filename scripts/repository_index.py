"""Build the GitHub file catalogue from tracked paths, independent of the OS locale."""
from __future__ import annotations

import argparse
import re
import subprocess
from pathlib import Path, PurePosixPath
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = "docs/repository"
# The first items in each group are entry points. Every folder is expanded below them.
GROUPS = (
    ("01-start", "소개와 실행 · Start", "README.md README.en.md docs/QUICK_START.md examples main.py RUN_SIMULATOR.bat launch_demo.ps1"),
    ("02-simulation", "예약과 시뮬레이션 · Simulation", "simulation swarm_3d_simulator.html maritime_detection_simulator.html visualization"),
    ("03-software", "서비스와 화면 · Software", "src api frontend desktop chatbot packages db"),
    ("04-data", "입력과 실험 · Data", "config data automation benchmarks notebooks results"),
    ("05-validation", "검증과 실증 · Validation", "docs/validation docs/EXTERNAL_EXECUTION_CHECKLIST.md docs/TEST_PROCEDURES.md docs/REPRODUCIBILITY.md docs/schemas tests specs"),
    ("06-website", "공개 사이트와 배포본 · Website", "docs/README.md docs/index.html docs/sky-signal.html docs/simulator.html docs/guides docs/images docs/vendor vendor build manifest.webmanifest sdacs-sw.js"),
    ("07-research", "연구와 발표 · Research", "docs/INDEX.md docs/architecture.md docs/report docs/presentation docs/paper docs/research docs"),
    ("08-delivery", "빌드와 운영 · Delivery", "scripts deployment docker helm monitoring Dockerfile Dockerfile.gpu Dockerfile.reproducible docker-compose.yaml docker-compose.gpu.yml docker-compose.reproducible.yml naver_blog_autopost"),
    ("09-project", "협업과 설정 · Project", "CONTRIBUTING.md SECURITY.md CHANGELOG.md VERSION.md ROADMAP.md STATUS_REPORT.md LICENSE CITATION.cff pyproject.toml package.json requirements.txt requirements.lock.txt requirements .github .githooks .claude .openai CLAUDE.md .dockerignore .gitattributes .gitignore .pre-commit-config.yaml .zenodo.json docs/repository"),
    ("10-archive", "이전 자료 · Archive", "archive docs/archive"),
)
WEBSITE = {"badges", "qr", "demo", "CNAME", "CNAME.example", "_config.yml", ".nojekyll", "robots.txt", "sitemap.xml"}
RULES = {item: i for i, (_, _, items) in enumerate(GROUPS) for item in items.split()}


def classify(path: str) -> tuple[int, int]:
    parts = path.split("/")
    key = parts[0]
    if key == "docs":
        specific = "/".join(parts[:2])
        if specific in RULES:
            key = specific
        elif parts[1] in WEBSITE or path.endswith((".html", ".webmanifest", ".js", ".ico", ".png", ".svg")):
            return RULES["docs/index.html"], len(GROUPS[RULES["docs/index.html"]][2].split())
    if key not in RULES:
        raise ValueError(f"Add a catalogue group for new root entry: {key}")
    group = RULES[key]
    return group, GROUPS[group][2].split().index(key)


def natural_key(path: str) -> tuple:
    return tuple((0, int(v)) if v.isdigit() else (1, v) for v in re.split(r"(\d+)", path.casefold()))


def link(path: str, label: str) -> str:
    # Markdown URLs need literal #, parentheses, spaces and non-ASCII path bytes escaped.
    return f"[{label}](../../{quote(path, safe='/')})"


def render(tracked: set[str]) -> dict[str, str]:
    tracked = tracked | {f"{OUTPUT}/{slug}.md" for slug, _, _ in GROUPS} | {f"{OUTPUT}/README.md"}
    sections: list[dict[str, list[str]]] = [{} for _ in GROUPS]
    for path in sorted(tracked, key=lambda p: (*classify(p), natural_key(p), p)):
        group, _ = classify(path)
        folder = str(PurePosixPath(path).parent)
        sections[group].setdefault(folder, []).append(path)

    index = [
        "# SDACS 저장소 길잡이 · File catalogue", "",
        "[프로젝트 소개](../../README.md) · [English](../../README.en.md) · [문서 주제별 찾기](../INDEX.md) · [이동 전후 경로](moved.md)", "",
        "처음이라면 **01 → 02 → 05** 순서로 일정 비교 예제, 시뮬레이터, 검증 절차를 살펴보세요. "
        "소개 페이지는 **06**, 보고서·발표 자료는 **07**, 빌드와 배포 절차는 **08**에 있습니다.", "",
        "Choose a numbered section, then use Ctrl+F / ⌘F for a file or folder name. "
        "Each tracked path appears in exactly one section. The root listing on GitHub keeps its default sort.", "",
        "| 순서 | 무엇을 찾으시나요? | 추적 파일 수 |", "|---:|---|---:|",
    ]
    pages = {}
    for i, (slug, title, _) in enumerate(GROUPS):
        folders = sections[i]
        total = sum(map(len, folders.values()))
        index.append(f"| {i + 1:02} | [{title}]({slug}.md) | {total:,} |")
        nav = ["[전체 순서 · All](README.md)"]
        for j, label in [(i - 1, "← 이전"), (i + 1, "다음 →")]:
            if 0 <= j < len(GROUPS):
                nav.append(f"[{label}]({GROUPS[j][0]}.md)")
        lines = [f"# {i + 1:02} · {title}", "", " · ".join(nav), "", f"파일 {total:,}개 · {len(folders)}개 경로", ""]
        for folder, files in folders.items():
            folder_link = link("", "저장소 루트 / Root") if folder == "." else link(folder, folder)
            lines.extend([f"## {folder_link} ({len(files):,})", ""])
            lines.extend(f"- {link(path, '`' + PurePosixPath(path).name + '`')}" for path in files)
            lines.append("")
        lines.append(" · ".join(nav))
        pages[f"{slug}.md"] = "\n".join(lines) + "\n"
    index += [
        f"| | **전체 · Total** | **{len(tracked):,}** |", "",
        "## 원본을 수정하는 곳", "",
        "| 대상 | 편집할 파일 | 갱신 명령 |", "|---|---|---|",
        "| 소개 페이지 | [docs/index.html](../index.html) | 정적 HTML 직접 편집 |",
        "| 신호등 체험 | [Python](../../examples/sky_signal.py) · [HTML 템플릿](../../examples/sky_signal.html.in) | `python -m examples.sky_signal --html docs/sky-signal.html` |",
        "| 3D 화면 | [swarm_3d_simulator.html](../../swarm_3d_simulator.html) | `python scripts/build_simulator.py` |",
        "| 전체 파일 목록 | [분류 규칙](../../scripts/repository_index.py) | 파일 추가·이동 후 `git add`로 대상 경로를 등록하고 `python scripts/repository_index.py` 실행 |",
        "",
        "목록은 Git에 등록된 경로를 기준으로 생성합니다. 로컬 캐시와 임시 결과는 제외됩니다. "
        "`python scripts/repository_index.py --check`로 누락과 오래된 목록을 확인합니다.",
    ]
    pages["README.md"] = "\n".join(index) + "\n"
    return pages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Do not write files")
    args = parser.parse_args()
    tracked = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")) - {""}
    pages = render(tracked)
    current = True
    for filename, body in pages.items():
        path = ROOT / OUTPUT / filename
        if args.check:
            if (f"{OUTPUT}/{filename}" not in tracked or not path.is_file()
                    or path.read_text(encoding="utf-8") != body):
                print(f"Stale or untracked catalogue: {filename}")
                current = False
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8", newline="\n")
    if not current:
        print("Run python scripts/repository_index.py and stage the catalogue")
        return 1
    print(f"Catalogue: {len(pages)} pages for {len(tracked | {f'{OUTPUT}/{p}' for p in pages})} paths")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
