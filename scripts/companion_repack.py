#!/usr/bin/env python3
"""Repack a Chinese companion package for another regional TitleID.

The companion host matches a package to the running game by the manifest's title_id
(engine/peanuts/peanuts.c rt_scan_root, engine/peanuts/rt/mods/mod_module.cpp), so one game's
regional titles each need their own .dsmod.zip. The package's bytes stay the same; only the
title_id is rewritten:

  - dualscreen/manifest.json: "title_id" and module.libraries.<platform>.path ("modules/<platform>/<TITLE>.so")
  - package.json: "title_id"
  - dualscreen/load-plans/*.json and dualscreen/guest/<build>/load-plan.json: "title_id"
  - dualscreen/modules/<platform>/<OLD>.so -> <NEW>.so (the module bytes and their sha256 stay as they are)

Usage:
    python3 scripts/companion_repack.py <base.dsmod.zip> <new-title-id> [--package <Package>] [--out <dir>]

--package overrides the package name the base file name gives (when the record keeps another spelling).

Writes <NEW TITLE ID>-<Package>-<version>.dsmod.zip (next to the base zip, or into --out) and prints
the sha256, size and the regions entry to paste into app/src/main/res/raw/companions_cn.json.
Exits 1 on a package that does not name its title or whose module paths are not the expected ones.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import zipfile

TITLE = re.compile(r'^(?:0[xX])?([0-9A-Fa-f]{16})$')


def fail(msg):
    print(f'companion_repack: {msg}', file=sys.stderr)
    sys.exit(1)


def tidy(text):
    """JSON with the package's two-space indent, as the packages ship it."""
    return json.dumps(text, ensure_ascii=False, indent=2) + '\n'


def replace_title(obj, old, new):
    hits = 0

    def walk(x):
        nonlocal hits
        if isinstance(x, dict):
            for k, v in x.items():
                if k == 'title_id' and isinstance(v, str) and re.sub(r'^0[xX]', '', v).upper() == old:
                    x[k] = ('0x' if v.lower().startswith('0x') else '') + new
                    hits += 1
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    walk(obj)
    return hits


def main():
    ap = argparse.ArgumentParser(description='Repack a Chinese companion package for another regional TitleID.')
    ap.add_argument('zip', help='the base .dsmod.zip')
    ap.add_argument('title', help='the target regional TitleID (16 hex digits)')
    ap.add_argument('--package', help='package name for the output file name (default: the base file name\'s)')
    ap.add_argument('--out', help='folder for the repacked zip (default: beside the base zip)')
    args = ap.parse_args()

    m = TITLE.match(args.title.strip())
    if not m:
        fail(f'{args.title} is not a 16 digit hex TitleID')
    new = m.group(1).upper()

    with zipfile.ZipFile(args.zip) as z:
        names = z.namelist()
        try:
            manifest = json.loads(z.read('dualscreen/manifest.json').decode('utf-8'))
            pkg = json.loads(z.read('package.json').decode('utf-8'))
        except KeyError as e:
            fail(f'not a companion package: no {e.args[0]}')
        old_raw = manifest.get('title_id') if isinstance(manifest, dict) else None
        mo = TITLE.match(str(old_raw or ''))
        if not mo:
            fail('the manifest names no title_id')
        old = mo.group(1).upper()
        if old == new:
            fail(f'the package is already for {new}')
        base = os.path.basename(args.zip)
        mm = re.match(r'^[0-9A-Fa-f]{16}-([A-Za-z0-9]+)-([0-9][0-9A-Za-z.\-]*)\.dsmod\.zip$', base)
        if not mm:
            fail(f'{base} is not named <TITLEID>-<Package>-<version>.dsmod.zip, so the package name and version are unknown')
        package, version = args.package or mm.group(1), mm.group(2)
        if not re.match(r'^[A-Za-z0-9]+$', package):
            fail(f'{package!r} is not a plain package name')
        if len(version) > 32 or '..' in version:
            fail(f'the file name gives no usable version ({version!r})')

        rewrites = {}

        # manifest: title_id and the module libraries' paths (mod_module.cpp: modules/<platform>/<title>.so)
        replace_title(manifest, old, new)
        libraries = (manifest.get('module') or {}).get('libraries') or {}
        pkg_libraries = (pkg.get('module') or {}).get('libraries') or {}
        renames = {}
        for platform, entry in libraries.items():
            path = entry.get('path') if isinstance(entry, dict) else None
            want = f'modules/{platform}/{old}.so'
            if path != want:
                fail(f'module library for {platform} is {path!r}, expected {want!r}')
            entry['path'] = f'modules/{platform}/{new}.so'
            renames[f'dualscreen/{want}'] = f'dualscreen/modules/{platform}/{new}.so'
            pent = pkg_libraries.get(platform)
            if isinstance(pent, dict) and pent.get('path') == want:   # package.json repeats the library paths (CompanionFile)
                pent['path'] = f'modules/{platform}/{new}.so'
        rewrites['dualscreen/manifest.json'] = tidy(manifest).encode('utf-8')

        replace_title(pkg, old, new)
        rewrites['package.json'] = tidy(pkg).encode('utf-8')

        for n in names:
            if n.endswith('.json') and n not in rewrites:   # load plans: dualscreen/load-plans/*.json, dualscreen/guest/<build>/load-plan.json
                plan = json.loads(z.read(n).decode('utf-8'))
                if replace_title(plan, old, new):
                    rewrites[n] = tidy(plan).encode('utf-8')

        out_dir = args.out or os.path.dirname(os.path.abspath(args.zip))
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, f'{new}-{package}-{version}.dsmod.zip')
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as w:
            for n in names:
                target = renames.get(n, n)
                data = rewrites.get(n)
                w.writestr(target, data if data is not None else z.read(n))

    raw = open(out, 'rb').read()
    print(f'{out}')
    print(f'  {len(raw)} bytes, sha256 {hashlib.sha256(raw).hexdigest()}')
    print('regions entry to add to the package\'s record in app/src/main/res/raw/companions_cn.json:')
    print('    {')
    print(f'      "titleId": "{new}",')
    print(f'      "size": {len(raw)},')
    print(f'      "url": "https://github.com/pisce188/peanuts-native-companion-releases-CN/releases/download/<TAG>/{os.path.basename(out)}",')
    print(f'      "sha256": "{hashlib.sha256(raw).hexdigest()}"')
    print('    }')


if __name__ == '__main__':
    main()
