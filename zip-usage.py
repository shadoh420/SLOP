"""What takes the space inside a ZIP (or pk3): uncompressed bytes and file count per folder, largest first.

Members are grouped by their first DEPTH path parts; files that sit higher than DEPTH are grouped as
"(root) .<extension>".

Usage:
  python zip-usage.py ARCHIVE.zip [--depth N] [--top N]
"""
import argparse
import os
import sys
import zipfile
from collections import Counter


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('archive')
    parser.add_argument('--depth', type=int, default=1, help='path parts per group (default 1)')
    parser.add_argument('--top', type=int, default=0, help='rows to print (default all)')
    args = parser.parse_args()
    if args.depth < 1 or args.top < 0:
        parser.error('--depth must be at least 1 and --top not negative')
    files, sizes = Counter(), Counter()
    try:
        with zipfile.ZipFile(args.archive) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                parts = info.filename.replace('\\', '/').split('/')
                key = '/'.join(parts[:args.depth]) if len(parts) > args.depth else '(root) ' + (os.path.splitext(parts[-1])[1].lower() or '(none)')
                files[key] += 1
                sizes[key] += info.file_size
    except (OSError, zipfile.BadZipFile) as error:
        sys.exit(f'error: cannot open {args.archive}: {error}')
    rows = sorted(files, key=lambda k: -sizes[k])
    for k in rows[:args.top or None]:
        print(f'{files[k]:7} {sizes[k] / 1e6:10.1f} MB  {k}')
    print(f'{sum(files.values())} files, {sum(sizes.values()) / 1e6:.1f} MB uncompressed')


if __name__ == '__main__':
    main()
