"""Validate public links, then restore old bookmarks in the Pages checkout only."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

DOCS = Path(__file__).resolve().parents[1] / "docs"

# Keep local sources canonical. The old /docs/*.html URLs have the same depth
# as /guides/*.html, so relative links and fragment identifiers still work.
ALIASES = {
    "CODEX_PLAN.md": "archive/CODEX_PLAN.md",
    "PERMALINK_GUIDE.md": "maintenance/PERMALINK_GUIDE.md",
    "POST_200_DIRECTIONS.md": "archive/POST_200_DIRECTIONS.md",
    "PR_CLEANUP.md": "archive/PR_CLEANUP.md",
    "TBD_PLACEHOLDERS_CHECKLIST.md": "maintenance/TBD_PLACEHOLDERS_CHECKLIST.md",
    "docs/architecture.html": "guides/architecture.html",
    "docs/architecture.md": "architecture.md",
    "docs/gpu-benchmark.html": "guides/gpu-benchmark.html",
    "docs/gpu_benchmark_report.md": "archive/gpu_benchmark_report_site.md",
    "docs/midterm-presentation-script.html": "guides/midterm-presentation-script.html",
    "docs/midterm_presentation_script.md": "midterm_presentation_script.md",
    "docs/presentation-script.html": "guides/presentation-script.html",
    "docs/presentation_script.md": "presentation_script.md",
    "docs/user-manual.html": "guides/user-manual.html",
    "docs/user_manual.md": "user_manual.md",
    "final_status_summary.md": "archive/final_status_summary.md",
    "precision_review_report.md": "archive/precision_review_report.md",
    "presentation_remaining_tasks.md": "presentation/presentation_remaining_tasks.md",
    "qa_response_card.md": "presentation/qa_response_card.md",
    "rehearsal_script.md": "presentation/rehearsal_script.md",
    "verification_report.md": "archive/verification_report.md",
    "scenarios.html": "scenario_comparison.html",
    "test-report.html": "test_report.html",
}


def prepare_aliases(docs: Path, *, publish: bool = False) -> None:
    for previous, current in ALIASES.items():
        source = docs / current
        if not source.is_file():
            raise FileNotFoundError(f"Missing Pages source: {current}")
        alias = docs / previous
        if alias.exists() and alias.read_bytes() != source.read_bytes():
            raise FileExistsError(f"Pages alias would overwrite an existing page: {previous}")
    if publish:
        for previous, current in ALIASES.items():
            alias = docs / previous
            alias.parent.mkdir(parents=True, exist_ok=True)
            if not alias.exists():
                shutil.copyfile(docs / current, alias)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true", help="Write aliases in a disposable Pages checkout")
    args = parser.parse_args()
    prepare_aliases(DOCS, publish=args.publish)
    print(f"{len(ALIASES)} Pages aliases {'published' if args.publish else 'verified'}")
