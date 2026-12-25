"""Keeps the app's Chinese dictionary in step with l10n/.

The source is ``l10n/zh_CN.tsv`` (English text <TAB> Chinese) and ``l10n/zh_CN.patterns.tsv`` (rule <TAB>
replacement); the app reads them from its assets (``app/src/main/assets/l10n/``, Tr.init). This tool copies
them there, checks the rules against ``l10n/patterns_test.tsv`` and, with ``--check``, stops when the copy is
behind the source (CI runs that).

    python3 -m tools.l10n.sync            # copy into the app's assets
    python3 -m tools.l10n.sync --check    # fail when the assets differ from l10n/ or a rule fails its test
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from . import dict as catalog_dict

ROOT = Path(__file__).resolve().parents[2]
L10N = ROOT / "l10n"
ASSETS = ROOT / "app" / "src" / "main" / "assets" / "l10n"
EXACT = L10N / "zh_CN.tsv"
PATTERNS = L10N / "zh_CN.patterns.tsv"
TESTS = L10N / "patterns_test.tsv"
COPIED = (EXACT.name, PATTERNS.name)


def check_tests(catalog: catalog_dict.Catalog) -> None:
    """Every row of l10n/patterns_test.tsv must translate to its expected Chinese (and stay as it is)."""
    for lineno, source, expected in catalog_dict.read_tests(TESTS):
        got = catalog.show(source)
        if got != expected:
            raise catalog_dict.CatalogError(
                "%s:%d: %r shows as %r, not %r" % (TESTS, lineno, source, got, expected)
            )
        again = catalog.show(expected)
        if again != expected:
            raise catalog_dict.CatalogError(
                "%s:%d: the Chinese %r changes when it goes through Tr again (%r)" % (TESTS, lineno, expected, again)
            )


def sync(check: bool) -> int:
    catalog = catalog_dict.read_catalog(EXACT, PATTERNS)
    check_tests(catalog)
    stale: List[str] = []
    for name in COPIED:
        src, dst = L10N / name, ASSETS / name
        if not check:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        elif not dst.exists() or dst.read_bytes() != src.read_bytes():
            stale.append(str(dst.relative_to(ROOT)))
    if stale:
        print("out of date (run python3 -m tools.l10n.sync): " + ", ".join(stale), file=sys.stderr)
        return 1
    print("%d texts, %d rules%s" % (len(catalog.exact), len(catalog.rules), "" if check else ", copied into the app's assets"))
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="only check: the assets must already match l10n/")
    args = ap.parse_args(argv)
    try:
        return sync(args.check)
    except catalog_dict.CatalogError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
