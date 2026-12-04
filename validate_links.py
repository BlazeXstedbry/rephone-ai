#!/usr/bin/env python3
"""Automated internal link and screen validator for RePhone AI — Multiverse."""

from html.parser import HTMLParser
from pathlib import Path
import sys
from urllib.parse import unquote

REQUIRED_SCREENS = [
    "overview_rephone_ai",
    "price_simulator_rephone_ai",
    "advanced_valuation_rephone_ai",
    "fair_deal_detector_rephone_ai",
    "depreciation_simulator_rephone_ai",
    "model_laboratory_rephone_ai",
    "explainable_ai_rephone_ai",
    "dataset_explorer_rephone_ai",
    "market_intelligence_rephone_ai",
    "mathematical_playground_rephone_ai",
    "model_retraining_rephone_ai",
]

IGNORED_SCHEMES = ("http://", "https://", "//", "mailto:", "tel:", "javascript:", "data:", "#")


class LinkExtractor(HTMLParser):
    """Collect href and src attributes from HTML documents."""

    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for attr_name, attr_val in attrs:
            if attr_name in ("href", "src") and attr_val:
                self.refs.append((attr_name, attr_val.strip()))


def is_ignored(ref: str) -> bool:
    return not ref or ref.startswith(IGNORED_SCHEMES)


def main() -> int:
    root = Path(__file__).resolve().parent
    frontend_dir = root / "frontend"

    if not frontend_dir.is_dir():
        print(f"ERROR: Missing frontend directory at {frontend_dir}")
        return 1

    missing_screens: list[str] = []
    html_files: list[Path] = []

    index_file = frontend_dir / "index.html"
    if not index_file.is_file():
        missing_screens.append("frontend/index.html")
    else:
        html_files.append(index_file)

    for screen in REQUIRED_SCREENS:
        code_html = frontend_dir / screen / "code.html"
        if not code_html.is_file():
            missing_screens.append(f"frontend/{screen}/code.html")
        else:
            html_files.append(code_html)

    if missing_screens:
        print("MISSING REQUIRED FILES:")
        for item in missing_screens:
            print(f"  - {item}")
        return 1

    broken_links: list[tuple[str, str, str]] = []
    checked_count = 0

    for html_path in html_files:
        parser = LinkExtractor()
        parser.feed(html_path.read_text(encoding="utf-8"))
        for attr, ref in parser.refs:
            if is_ignored(ref):
                continue
            clean_ref = unquote(ref.split("#", 1)[0].split("?", 1)[0])
            if not clean_ref:
                continue
            checked_count += 1
            if clean_ref.startswith("/"):
                target = (frontend_dir / clean_ref.lstrip("/")).resolve()
            else:
                target = (html_path.parent / clean_ref).resolve()
            if not target.exists():
                rel_src = html_path.relative_to(root)
                broken_links.append((str(rel_src), f"{attr}={ref}", str(target)))

    print(f"Checked {len(html_files)} HTML files (11 screens + index.html) and {checked_count} internal references.")

    if broken_links:
        print(f"FOUND {len(broken_links)} BROKEN INTERNAL LINKS:")
        for src, ref, resolved in broken_links:
            print(f"  - {src}: {ref} -> missing {resolved}")
        return 1

    print("PASS: All 11 required screens exist and all internal links resolve cleanly.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
