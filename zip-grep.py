"""Search inside ZIP-format archives (.zip, .pk3, .pk4, .vl2, ...): list members by name, or grep their text.

Usage:
  python zip-grep.py ARCHIVE|FOLDER [...] --name TEXT                   members whose path contains TEXT
  python zip-grep.py ARCHIVE|FOLDER [...] -e REGEX [-e REGEX] [--name TEXT] [--ext .cs .mis]

Folders are searched recursively for files with the --archives extensions. Text search is case-insensitive,
reads members as Latin-1 and skips members over --max-mb (default 4). Output: archive:member:line: text.
Exit code 1 when nothing matches.
"""
import argparse
import os
import re
import sys
import zipfile


def archives(items, exts):
    for item in items:
        if os.path.isdir(item):
            for folder, _, files in os.walk(item):
                for name in sorted(files):
                    if name.lower().endswith(exts):
                        yield os.path.join(folder, name)
        elif os.path.isfile(item):
            yield item
        else:
            sys.exit(f'error: no such file or folder: {item}')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('paths', nargs='+')
    parser.add_argument('-e', '--regex', action='append', default=[], help='text pattern (repeatable; any matches)')
    parser.add_argument('--name', help='only members whose path contains this text')
    parser.add_argument('--ext', nargs='+', help='only members with these extensions, e.g. .cs .txt')
    parser.add_argument('--archives', nargs='+', default=['.zip', '.pk3', '.pk4', '.vl2'], help='archive extensions in folders')
    parser.add_argument('--max-mb', type=float, default=4.0)
    args = parser.parse_args()
    if not args.regex and not args.name:
        parser.error('give --name, -e REGEX, or both')
    try:
        patterns = [re.compile(p, re.I) for p in args.regex]
    except re.error as error:
        parser.error(f'bad regex: {error}')
    exts = tuple(e.lower() for e in args.ext) if args.ext else None
    hits = 0
    for path in archives(args.paths, tuple(e.lower() for e in args.archives)):
        try:
            z = zipfile.ZipFile(path)
        except (OSError, zipfile.BadZipFile) as error:
            print(f'{path}: unreadable ({error})', file=sys.stderr)
            continue
        with z:
            for info in z.infolist():
                name = info.filename
                if info.is_dir() or (args.name and args.name.lower() not in name.lower()) or (exts and not name.lower().endswith(exts)):
                    continue
                if not patterns:
                    print(f'{path}:{name} ({info.file_size} bytes)')
                    hits += 1
                    continue
                if info.file_size > args.max_mb * 2**20:
                    continue
                for n, line in enumerate(z.read(info).decode('latin-1').splitlines(), 1):
                    if any(p.search(line) for p in patterns):
                        print(f'{path}:{name}:{n}: {line.strip()[:200]}')
                        hits += 1
    return 0 if hits else 1


if __name__ == '__main__':
    sys.exit(main())
