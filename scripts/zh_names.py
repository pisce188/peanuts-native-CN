#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""The games' Chinese names, release/zh-names.tsv: title ID, the Chinese name players read, where it came from.

Two sources, the manual one winning:

- the HK eShop's official Traditional Chinese title (blawar/titledb, HK.zh.json: an object keyed by nsuid, each entry's id
  being the title ID and its name the name Nintendo gives the game in Hong Kong), converted to Simplified Chinese and put
  into Nintendo's own Simplified wording (TERMS below: 薩爾達傳說 is 塞尔达传说, not 萨尔达传说); a name without any
  Chinese in it is no name at all and is left out;
- release/zh-names.manual.tsv: the names of games Hong Kong does not give a Chinese title (usually ones it does not sell),
  written by hand.

  python3 scripts/zh_names.py            # write release/zh-names.tsv (needs opencc-python-reimplemented for the conversion)
  python3 scripts/zh_names.py --refresh  # the same, fetching HK.zh.json first (network; HTTPS_PROXY is honoured)
  python3 scripts/zh_names.py --check    # exit 1 when the written file differs or breaks the rules (no network)

scripts/games_catalog.py reads release/zh-names.tsv into the catalog (name_zh), which the app shows as the game's name.
"""
from pathlib import Path
import json
import re
import sys
import unicodedata
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
OUT = 'release/zh-names.tsv'
MANUAL = 'release/zh-names.manual.tsv'
TITLES = 'release/release-titles.txt'
URL = 'https://raw.githubusercontent.com/blawar/titledb/master/HK.zh.json'
HEAD = ('# Chinese names of the games this app ships: title ID, the name, where it came from (hk: the HK eShop\'s official title,\n'
        '# simplified; manual: release/zh-names.manual.tsv). Written by scripts/zh_names.py --refresh.')
# Nintendo's Simplified Chinese wording for the terms the HK titles spell in the Traditional Taiwanese way
TERMS = [('玛利欧赛车', '马力欧卡丁车'), ('玛利欧', '马力欧'), ('萨尔达', '塞尔达'), ('精灵宝可梦', '宝可梦'),
         ('神奇宝贝', '宝可梦'), ('星际火狐', '星际火狐'), ('密特罗德', '密特罗德')]
FULL = {ord(c): ord('0') + i for i, c in enumerate('０１２３４５６７８９')}
FULL.update({ord(c): ord('A') + i for i, c in enumerate('ＡＢＣＤＥＦＧＨＩＪＫＬＭＮＯＰＱＲＳＴＵＶＷＸＹＺ')})
FULL.update({ord(c): ord('a') + i for i, c in enumerate('ａｂｃｄｅｆｇｈｉｊｋｌｍｎｏｐｑｒｓｔｕｖｗｘｙｚ')})


class Problem(Exception):
    pass


def kana(text):
    return any('\u3040' <= c <= '\u30ff' for c in text)


def cjk(text):
    return not kana(text) and any('\u3400' <= c <= '\u9fff' or '\uf900' <= c <= '\ufaff' for c in text)


def titles(root=ROOT):
    return [t.strip() for t in (root / TITLES).read_text(encoding='utf-8').split() if t.strip()]


def rows(text):
    """The file's rows: (title ID, name, source)"""
    out = []
    for ln in text.splitlines():
        if not ln.strip() or ln.startswith('#'):
            continue
        cells = [c.strip() for c in ln.split('\t')]
        if len(cells) < 3:
            raise Problem(f'a row needs three cells (title ID, name, source): {ln!r}')
        out.append((cells[0], cells[1], cells[2]))
    return out


def manual(root=ROOT):
    path = root / MANUAL
    if not path.is_file():
        return {}
    out = {}
    for ln in path.read_text(encoding='utf-8').splitlines():
        if not ln.strip() or ln.startswith('#'):
            continue
        cells = [c.strip() for c in ln.split('\t')]
        if len(cells) < 2:
            raise Problem(f'{MANUAL}: a row needs two cells (title ID, name): {ln!r}')
        tid, name = cells[0], cells[1]
        if not re.fullmatch(r'[0-9A-F]{16}', tid):
            raise Problem(f'{MANUAL}: {tid} is no title ID')
        out[tid] = name
    return out


def convert(name):
    """The HK eShop's title in Nintendo's Simplified Chinese"""
    try:
        import opencc
    except ImportError:
        raise Problem('the conversion needs opencc: python3 -m pip install opencc-python-reimplemented')
    text = opencc.OpenCC('t2s').convert(unicodedata.normalize('NFC', name)).translate(FULL)
    for a, b in TERMS:
        text = text.replace(a, b)
    return re.sub(r'\s+', ' ', text).strip()


def hk_names(source):
    """title ID → the HK eShop's name, from HK.zh.json's bytes"""
    data = json.loads(source if isinstance(source, str) else source.decode('utf-8'))
    out = {}
    for entry in data.values():
        if isinstance(entry, dict) and entry.get('id') and entry.get('name'):
            out.setdefault(entry['id'], entry['name'])
    return out


def fetch(url=URL):
    print(f'zh_names: fetching {url}…', file=sys.stderr)
    req = urllib.request.Request(url, headers={'User-Agent': 'peanuts-native zh_names'})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()


def build(hk, root=ROOT):
    """Every shipped game that has a Chinese name, in title ID order"""
    man = manual(root)
    out = {}
    for tid in titles(root):
        if tid in man:
            out[tid] = (man[tid], 'manual')
            continue
        name = hk.get(tid)
        if name and cjk(name):
            converted = convert(name)
            if cjk(converted):
                out[tid] = (converted, 'hk')
    return out


def render(names):
    return HEAD + '\n' + ''.join(f'{tid}\t{name}\t{source}\n' for tid, (name, source) in sorted(names.items()))


def check(root=ROOT, warn=print):
    path = root / OUT
    if not path.is_file():
        raise Problem(f'{OUT} is missing: run python3 scripts/zh_names.py')
    shipped = set(titles(root))
    seen, problems = set(), []
    for tid, name, source in rows(path.read_text(encoding='utf-8')):
        if tid in seen:
            problems.append(f'{OUT}: {tid} is listed twice')
        seen.add(tid)
        if tid not in shipped:
            problems.append(f'{OUT}: {tid} ({name}) does not ship (release-titles.txt)')
        if source not in ('hk', 'manual'):
            problems.append(f'{OUT}: {tid} has source {source!r}, not hk or manual')
        if not cjk(name):
            problems.append(f'{OUT}: {tid} has no Chinese in its name ({name!r})')
    for tid in manual(root):
        if tid not in shipped:
            problems.append(f'{MANUAL}: {tid} does not ship (release-titles.txt)')
    for p in problems:
        warn(f'zh_names: {p}')
    return not problems


def main(argv):
    root = ROOT
    refresh = '--refresh' in argv
    if '--check' in argv:
        ok = check(root)
        print('zh_names: %s' % ('ok' if ok else 'problems above'), file=sys.stderr)
        return 0 if ok else 1
    if refresh:
        hk = hk_names(fetch())
    else:
        path = root / OUT
        if not path.is_file():
            raise Problem(f'{OUT} is missing: run python3 scripts/zh_names.py --refresh')
        hk = hk_names(fetch()) if '--online' in argv else {}
    if refresh or '--online' in argv:
        names = build(hk, root)
    else:   # offline: keep the sources the file already gives, refresh only the manual rows
        man = manual(root)
        names = {tid: (man.get(tid, name), 'manual' if tid in man else source)
                 for tid, name, source in rows((root / OUT).read_text(encoding='utf-8'))}
        for tid in titles(root):
            if tid in man and tid not in names:
                names[tid] = (man[tid], 'manual')
    text = render(names)
    path = root / OUT
    changed = not path.is_file() or path.read_text(encoding='utf-8') != text
    path.write_text(text, encoding='utf-8')
    hk_n = sum(1 for _, s in names.values() if s == 'hk')
    print(f'zh_names: {len(names)} games have a Chinese name ({hk_n} from the HK eShop, {len(names) - hk_n} manual); '
          f'{"written" if changed else "unchanged"} {OUT}', file=sys.stderr)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1:]))
    except Problem as e:
        print(f'zh_names: {e}', file=sys.stderr)
        sys.exit(1)
