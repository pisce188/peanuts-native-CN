"""The Chinese dictionary and the translation ``dev.peanuts.app.Tr`` does.

The catalog is two TSV files: ``l10n/zh_CN.tsv`` (English text <TAB> Chinese) and
``l10n/zh_CN.patterns.tsv`` (rule <TAB> replacement). ``tools/l10n/sync.py`` copies both into
``app/src/main/assets/l10n/``, where the app reads them in ``Tr.init``.

A rule is a regular expression that must match the whole text (``Matcher.matches()`` in Tr), and
``$1``..``$9`` in its replacement stand for the captured parts, each put through the dictionary in
turn; ``$$`` is a dollar sign. A text that already holds a Chinese character is left alone, so a
label the screens read back and hand to Tr a second time stays as it is (as Tr does).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Pattern, Tuple

HAN = re.compile(r'[\u4e00-\u9fff]')
_GROUP = re.compile(r'\$(?:(\d+)|\$)')


class CatalogError(ValueError):
    """A catalog file is malformed."""


@dataclass
class Rule:
    source: str
    replacement: str
    compiled: Pattern[str] = field(repr=False, default=None)  # type: ignore[assignment]

    def apply(self, text: str, translate: Optional[Callable[[str], Optional[str]]] = None) -> Optional[str]:
        match = self.compiled.fullmatch(text)
        if match is None:
            return None
        return _expand(self.replacement, match, translate)


@dataclass
class Catalog:
    exact: Dict[str, str]
    rules: List[Rule]

    def translate(self, text: str, depth: int = 2) -> Optional[str]:
        """The Chinese of ``text``, or None when neither the words nor a rule know it."""
        if not text or HAN.search(text):
            return None
        return self._look(text, depth)

    def _look(self, text: str, depth: int) -> Optional[str]:
        if text in self.exact:
            return self.exact[text]
        if depth <= 0:
            return None
        for rule in self.rules:
            hit = rule.apply(text, lambda part: self._look(part, depth - 1))
            if hit is not None:
                return hit
        return None

    def show(self, text: str) -> str:
        """What the app shows for ``text``: its Chinese, else the text itself."""
        hit = self.translate(text)
        return text if hit is None else hit


def _expand(replacement: str, match: "re.Match[str]", translate) -> str:
    def repl(m: "re.Match[str]") -> str:
        if m.group(1) is None:
            return "$"
        number = int(m.group(1))
        if number == 0:
            return match.group(0)
        value = match.group(number)
        if value is None:
            return ""
        if translate is not None:
            hit = translate(value)
            if hit is not None:
                return hit
        return value

    return _GROUP.sub(repl, replacement)


def _check_rule(source: str, replacement: str, path: Path, line: int) -> Pattern[str]:
    if not source:
        raise CatalogError("%s:%d: empty rule" % (path, line))
    try:
        compiled = re.compile(source, re.S)   # Tr compiles a rule with Pattern.DOTALL
    except re.error as exc:
        raise CatalogError("%s:%d: invalid rule %r: %s" % (path, line, source, exc)) from exc
    groups = compiled.groups
    for m in re.finditer(r'\$', replacement):
        tail = replacement[m.end():]
        if tail.startswith("$"):
            continue
        if not tail[:1].isdigit():
            raise CatalogError("%s:%d: replacement %r has a '$' that is neither $1 nor $$" % (path, line, replacement))
    for m in _GROUP.finditer(replacement):
        if m.group(1) is not None and int(m.group(1)) > groups:
            raise CatalogError(
                "%s:%d: replacement %r names $%s but the rule has %d groups"
                % (path, line, replacement, m.group(1), groups)
            )
    return compiled


def _rows(path: Path) -> List[Tuple[int, List[str]]]:
    out: List[Tuple[int, List[str]]] = []
    if not path.exists():
        return out
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        out.append((lineno, raw.split("\t")))
    return out


def read_exact(path: Path) -> Dict[str, str]:
    entries: Dict[str, str] = {}
    for lineno, fields in _rows(path):
        if len(fields) != 2:
            raise CatalogError("%s:%d: expected 'English<TAB>Chinese', got %d columns" % (path, lineno, len(fields)))
        source, target = fields
        if not source or not target:
            raise CatalogError("%s:%d: an empty side" % (path, lineno))
        if HAN.search(source):
            raise CatalogError("%s:%d: the English %r holds a Chinese character" % (path, lineno, source))
        if not HAN.search(target) and source == target:
            raise CatalogError("%s:%d: %r is its own translation" % (path, lineno, source))
        if source in entries and entries[source] != target:
            raise CatalogError("%s:%d: %r is translated twice" % (path, lineno, source))
        entries[source] = target
    return entries


def read_rules(path: Path) -> List[Rule]:
    rules: List[Rule] = []
    for lineno, fields in _rows(path):
        if len(fields) != 2:
            raise CatalogError("%s:%d: expected 'rule<TAB>replacement', got %d columns" % (path, lineno, len(fields)))
        source, replacement = fields
        compiled = _check_rule(source, replacement, path, lineno)
        rules.append(Rule(source, replacement, compiled))
    return rules


def read_catalog(exact_path: Path, patterns_path: Path) -> Catalog:
    return Catalog(read_exact(exact_path), read_rules(patterns_path))


def read_tests(path: Path) -> List[Tuple[int, str, str]]:
    out: List[Tuple[int, str, str]] = []
    for lineno, fields in _rows(path):
        if len(fields) != 2:
            raise CatalogError("%s:%d: expected 'English<TAB>Chinese', got %d columns" % (path, lineno, len(fields)))
        out.append((lineno, fields[0], fields[1]))
    return out
