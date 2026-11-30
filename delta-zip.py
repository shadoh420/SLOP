"""Make or check an update ZIP that turns one folder (an old build) into another (the new build) by plain extraction.

  make   ZIP every file of NEW that is missing from OLD or differs from it (paths relative to the folder root)
  check  verify that OLD with ZIP extracted on top gives exactly NEW's files (no file is written)

Usage:
  python delta-zip.py make  OLD_DIR NEW_DIR UPDATE.zip [--allow-removed]
  python delta-zip.py check OLD_DIR UPDATE.zip NEW_DIR

A plain extract cannot delete files, so "make" refuses when NEW lacks files that OLD has, unless
--allow-removed (they are then listed, for you to delete by hand). "make" also runs "check" on its result.
"""
import argparse
import hashlib
import sys
import zipfile
from pathlib import Path


def files(root):
    if not root.is_dir():
        sys.exit(f'error: no such folder: {root}')
    return {p.relative_to(root).as_posix(): p for p in root.rglob('*') if p.is_file()}


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.digest()


def check(old, update, new):
    before, after = files(old), files(new)
    with zipfile.ZipFile(update) as z:
        if z.testzip() is not None:
            sys.exit(f'error: {update} is corrupt')
        inside = {n: hashlib.sha256(z.read(n)).digest() for n in z.namelist() if not n.endswith('/')}
    wrong = [n for n, p in after.items() if inside.get(n, digest(before[n]) if n in before else None) != digest(p)]
    extra = sorted(set(inside) - set(after))
    for n in wrong:
        print(f'differs or missing: {n}')
    for n in extra:
        print(f'in the update but not in the new folder: {n}')
    leftover = sorted(set(before) - set(after) - set(inside))
    for n in leftover:
        print(f'left over from the old folder (delete by hand): {n}')
    return not wrong and not extra


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    sub = parser.add_subparsers(dest='command', required=True)
    make = sub.add_parser('make')
    make.add_argument('old', type=Path)
    make.add_argument('new', type=Path)
    make.add_argument('zip', type=Path)
    make.add_argument('--allow-removed', action='store_true')
    chk = sub.add_parser('check')
    chk.add_argument('old', type=Path)
    chk.add_argument('zip', type=Path)
    chk.add_argument('new', type=Path)
    args = parser.parse_args()
    if args.command == 'check':
        if not args.zip.is_file():
            sys.exit(f'error: no such file: {args.zip}')
        ok = check(args.old, args.zip, args.new)
        print('OK' if ok else 'MISMATCH')
        return 0 if ok else 1
    before, after = files(args.old), files(args.new)
    removed = sorted(set(before) - set(after))
    if removed and not args.allow_removed:
        sys.exit('error: the new folder lacks files the old one has (a plain extract cannot delete them; '
                 '--allow-removed to continue):\n  ' + '\n  '.join(removed[:50]))
    if args.zip.exists():
        sys.exit(f'error: output exists: {args.zip}')
    changed = sorted(n for n, p in after.items() if n not in before or digest(p) != digest(before[n]))
    with zipfile.ZipFile(args.zip, 'x', zipfile.ZIP_DEFLATED) as z:
        for name in changed:
            z.write(after[name], name)
    print(f'{args.zip}: {len(changed)} changed or new files of {len(after)}')
    return 0 if check(args.old, args.zip, args.new) else 1


if __name__ == '__main__':
    sys.exit(main())
