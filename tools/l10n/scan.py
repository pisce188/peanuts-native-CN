"""Finds the English text a screen shows, so it can be put into l10n/zh_CN.tsv.

It reads the app's Java sources, takes every string literal, keeps the ones that look like text
rather than a key, a path or a format, and prints each with the call it is an argument of. It is a
review list, not an error list: a person picks what is text and translates it.

    python3 -m tools.l10n.scan app/src/main/java/dev/peanuts/ui/GamePage.java
    python3 -m tools.l10n.scan --missing app/src/main/java/dev/peanuts/ui      # leave out the translated ones
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Set, Tuple

from . import dict as catalog_dict

ROOT = Path(__file__).resolve().parents[2]
EXACT = ROOT / "l10n" / "zh_CN.tsv"

# Calls whose string arguments are never shown on a screen: keys, paths that logic compares, logs.
NOT_TEXT = {
    "equals", "equalsIgnoreCase", "contentEquals", "startsWith", "endsWith", "contains", "containsKey",
    "indexOf", "lastIndexOf", "matches", "split", "join", "append", "format", "replace", "replaceAll",
    "replaceFirst", "compile", "forName", "getDeclaredMethod", "getDeclaredField", "getMethod", "getField",
    "getString", "optString", "getBoolean", "optBoolean", "getInt", "optInt", "getLong", "optLong",
    "getDouble", "optDouble", "getJSONObject", "optJSONObject", "getJSONArray", "optJSONArray",
    "putString", "putBoolean", "putInt", "putLong", "putFloat", "putExtra", "getStringExtra",
    "getBooleanExtra", "getIntExtra", "put", "get", "getOrDefault", "valueOf", "parse", "decode",
    "log", "w", "e", "i", "d", "v", "wtf", "println", "print", "printf", "i18n", "tag", "key", "mode",
    "add", "addAll", "putAll", "remove", "newPlainText", "Log", "requireNonNull", "checkNotNull",
    "notify", "message", "reason", "what", "detail", "code", "trim", "substring", "concat",
    "setTag", "findViewById", "getResourceEntryName", "getIdentifier", "value", "getValue",
}

# A literal is text when it looks like a word or a sentence, not like a key or a path.
KEYLIKE = re.compile(r'^[a-z0-9_.:/\-]+$')
PATHLIKE = re.compile(r'^(/[A-Za-z0-9_.\-]+)+/?$|^[A-Za-z0-9_\-]+/[A-Za-z0-9_./\-]+$')
FORMAT_ONLY = re.compile(r'^[%\d\s.,:/\-+]*$')


def literals(source: str) -> Iterator[Tuple[str, int, int]]:
    """(text, offset, line) of every string literal in a Java source, its escapes decoded."""
    i, n, line = 0, len(source), 1
    while i < n:
        ch = source[i]
        if ch == "\n":
            line += 1
            i += 1
        elif ch == "/" and source.startswith("//", i):
            j = source.find("\n", i)
            i = n if j < 0 else j
        elif ch == "/" and source.startswith("/*", i):
            j = source.find("*/", i + 2)
            j = n if j < 0 else j + 2
            line += source.count("\n", i, j)
            i = j
        elif ch == "'":
            j = i + 1
            while j < n and source[j] != "'":
                j += 2 if source[j] == "\\" else 1
            i = j + 1
        elif ch == '"':
            j, out, start = i + 1, [], i
            while j < n:
                c = source[j]
                if c == '"':
                    break
                if c == "\\" and j + 1 < n:
                    e = source[j + 1]
                    if e == "u":
                        out.append(chr(int(source[j + 2:j + 6], 16)))
                        j += 6
                        continue
                    out.append({"n": "\n", "t": "\t", "r": "\r", "b": "\b", "f": "\f", "0": "\0"}.get(e, e))
                    j += 2
                    continue
                out.append(c)
                j += 1
            text = "".join(out)
            yield text, start, line
            line += source.count("\n", i, j)
            i = j + 1
        else:
            i += 1


def call_before(source: str, offset: int) -> str:
    """The name of the call a literal at ``offset`` is an argument of, dotted down to its last name."""
    i = offset - 1
    while i >= 0 and source[i] in " \t\r\n":
        i -= 1
    if i < 0 or source[i] not in ",(":
        return ""
    depth = 0
    while i >= 0:
        c = source[i]
        if c in ")]":
            depth += 1
        elif c in "([":
            if depth == 0:
                name = re.search(r'([A-Za-z_$][\w$.]*)\s*$', source[max(0, i - 80):i])
                return name.group(1) if name else ""
            depth -= 1
        elif c in ";{}" and depth == 0:
            return ""
        i -= 1
    return ""


def is_text(text: str, call: str) -> bool:
    if len(text) < 2 or len(text) > 400:
        return False
    if not re.search(r'[A-Za-z]', text):
        return False
    last = call.split(".")[-1]
    if last in NOT_TEXT:
        return False
    if text.startswith("[RED] "):
        return False
    if text.startswith("http://") or text.startswith("https://") or text.startswith("content://"):
        return False
    if PATHLIKE.match(text) or KEYLIKE.match(text) or FORMAT_ONLY.match(text):
        return False
    if "%" in text and not re.search(r'[A-Za-z]{2,}', text):
        return False
    return True


def sources(paths: List[str]) -> List[Path]:
    out: List[Path] = []
    for p in paths:
        path = Path(p) if Path(p).is_absolute() else ROOT / p
        if path.is_dir():
            out.extend(sorted(path.rglob("*.java")))
        else:
            out.append(path)
    return out


def candidates(paths: List[str], missing: bool = False) -> Dict[str, Tuple[int, str, Set[str]]]:
    """text -> (times seen, one call it was passed to, files)"""
    known = catalog_dict.read_exact(EXACT) if missing and EXACT.exists() else {}
    seen: Dict[str, Tuple[int, str, Set[str]]] = {}
    for path in sources(paths):
        source = path.read_text(encoding="utf-8")
        for text, offset, _ in literals(source):
            call = call_before(source, offset)
            if not is_text(text, call):
                continue
            if missing and text in known:
                continue
            count, first, files = seen.get(text, (0, call, set()))
            files.add(path.name)
            seen[text] = (count + 1, first, files)
    return seen


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", help="Java files or folders holding them")
    ap.add_argument("--missing", action="store_true", help="leave out the texts l10n/zh_CN.tsv already has")
    ap.add_argument("--context", action="store_true", help="print the call each text is an argument of")
    args = ap.parse_args(argv)
    seen = candidates(args.paths, args.missing)
    for text in sorted(seen, key=lambda t: (-seen[t][0], t)):
        count, call, files = seen[text]
        where = ",".join(sorted(files)[:3])
        line = "%d\t%s\t%s" % (count, text, where)
        if args.context:
            line += "\t" + call
        print(line)
    print("%d texts" % len(seen), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
