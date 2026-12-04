#!/usr/bin/env python3
"""Navigation validation script for RePhone AI — Multiverse (frontend/)."""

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

OBSOLETE_NAMES = (
    "OverviewDashboard.html",
    "PriceSimulator.html",
    "AdvancedValuation.html",
    "FairDealDetector.html",
    "DepreciationSimulator.html",
    "ModelLaboratory.html",
    "ExplainableAI.html",
    "DatasetExplorer.html",
    "MarketIntelligence.html",
    "MathematicalPlayground.html",
    "ModelRetraining.html",
)

REQUIRED_DOCS = [
    "index.html",
    "getting-started.html",
    "phone-selection.html",
    "price-simulator.html",
    "understanding-predictions.html",
    "model-laboratory.html",
    "explainable-ai.html",
    "depreciation.html",
    "fair-deal.html",
    "advanced-valuation.html",
    "market-intelligence.html",
    "dataset-explorer.html",
    "model-retraining.html",
    "mathematical-playground.html",
    "data-and-limitations.html",
    "provider-settings.html",
    "technical-architecture.html",
    "evaluator-guide.html",
    "faq.html",
    "glossary.html",
]

IGNORED_SCHEMES = ("http://", "https://", "//", "mailto:", "tel:", "javascript:", "data:")


class NavParser(HTMLParser):
    """Extract all href/src attributes and element ids from an HTML file."""

    def __init__(self) -> None:
        super().__init__()
        self.refs: list[tuple[str, str, str]] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for attr_name, attr_val in attrs:
            if attr_name == "id" and attr_val:
                self.ids.add(attr_val.strip())
            elif attr_name in ("href", "src"):
                self.refs.append((tag, attr_name, (attr_val or "").strip()))


def main() -> int:
    frontend_dir = Path(__file__).resolve().parent
    missing_files: list[str] = []
    screen_files: dict[str, Path] = {}
    doc_files: dict[str, Path] = {}

    index_file = frontend_dir / "index.html"
    if not index_file.is_file():
        missing_files.append("index.html")

    for screen in REQUIRED_SCREENS:
        target = frontend_dir / screen / "code.html"
        if not target.is_file():
            missing_files.append(f"{screen}/code.html")
        else:
            screen_files[screen] = target

    for doc_name in REQUIRED_DOCS:
        target = frontend_dir / "docs" / doc_name
        if not target.is_file():
            missing_files.append(f"docs/{doc_name}")
        else:
            doc_files[doc_name] = target

    if missing_files:
        print("FAIL: Missing required files:")
        for m in missing_files:
            print(f"  - {m}")
        return 1

    broken: list[str] = []
    obsolete: list[str] = []
    placeholders: list[str] = []
    reachable_screens: set[str] = set()
    screens_missing_docs_btn: list[str] = []
    checked_refs = 0

    all_html = (
        [("index.html", index_file)]
        + [(f"{s}/code.html", p) for s, p in screen_files.items()]
        + [(f"docs/{d}", p) for d, p in doc_files.items()]
    )
    parsed_cache: dict[Path, NavParser] = {}

    for _, html_path in all_html:
        p = NavParser()
        p.feed(html_path.read_text(encoding="utf-8"))
        parsed_cache[html_path.resolve()] = p

    docs_index_resolved = doc_files["index.html"].resolve()

    for label, html_path in all_html:
        parser = parsed_cache[html_path.resolve()]
        has_docs_index_link = False
        for tag, attr, ref in parser.refs:
            if ref.startswith(IGNORED_SCHEMES):
                continue
            if ref == "" or ref == "#":
                placeholders.append(f"{label}: <{tag} {attr}=\"{ref}\">")
                continue
            if ref.startswith("#"):
                anchor = ref[1:]
                checked_refs += 1
                if anchor not in parser.ids:
                    broken.append(f"{label}: {attr}=\"{ref}\" -> missing anchor id #{anchor}")
                continue
            if any(obs in ref for obs in OBSOLETE_NAMES):
                obsolete.append(f"{label}: <{tag} {attr}=\"{ref}\">")

            frag = ref.split("#", 1)[1] if "#" in ref else ""
            clean = unquote(ref.split("#", 1)[0].split("?", 1)[0])
            checked_refs += 1

            if clean.startswith("/"):
                resolved = (frontend_dir / clean.lstrip("/")).resolve()
            else:
                resolved = (html_path.parent / clean).resolve()

            if not resolved.exists():
                broken.append(f"{label}: {attr}=\"{ref}\" -> missing {resolved}")
            else:
                if frag and resolved in parsed_cache and frag not in parsed_cache[resolved].ids:
                    broken.append(f"{label}: {attr}=\"{ref}\" -> missing anchor #{frag} in {clean}")
                if tag == "a":
                    if resolved == docs_index_resolved:
                        has_docs_index_link = True
                    for screen in REQUIRED_SCREENS:
                        if resolved == screen_files[screen].resolve():
                            reachable_screens.add(screen)

        if label.endswith("/code.html") and not has_docs_index_link:
            screens_missing_docs_btn.append(label)

    unreachable = [s for s in REQUIRED_SCREENS if s not in reachable_screens]

    print("=== RePhone AI Navigation Validation Report ===")
    print(f"Screens verified: {len(screen_files)}/{len(REQUIRED_SCREENS)} (+ index.html)")
    print(f"Documentation pages verified: {len(doc_files)}/{len(REQUIRED_DOCS)}")
    print(f"Internal references checked: {checked_refs}")
    print(f"Reachable screens: {len(reachable_screens)}/{len(REQUIRED_SCREENS)}")

    has_error = False
    if obsolete:
        has_error = True
        print(f"\nOBSOLETE PATHS ({len(obsolete)}):")
        for item in obsolete:
            print(f"  - {item}")
    if placeholders:
        has_error = True
        print(f"\nPLACEHOLDER/EMPTY LINKS ({len(placeholders)}):")
        for item in placeholders:
            print(f"  - {item}")
    if broken:
        has_error = True
        print(f"\nBROKEN INTERNAL LINKS ({len(broken)}):")
        for item in broken:
            print(f"  - {item}")
    if unreachable:
        has_error = True
        print(f"\nUNREACHABLE SCREENS ({len(unreachable)}):")
        for item in unreachable:
            print(f"  - {item}")
    if screens_missing_docs_btn:
        has_error = True
        print(f"\nSCREENS MISSING /docs/index.html BUTTON ({len(screens_missing_docs_btn)}):")
        for item in screens_missing_docs_btn:
            print(f"  - {item}")

    if has_error:
        return 1

    print(f"\nPASS: All {len(screen_files)} screens + {len(doc_files)} documentation pages exist, all links/anchors resolve, and 0 broken links remain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
