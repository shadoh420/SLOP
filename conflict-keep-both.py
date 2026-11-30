"""Resolve merge-conflict hunks by keeping both sides: ours, a blank line, then theirs.

Meant for add/add conflicts where both sides appended independent entries (lists, changelogs, tests).
Handles the default and the diff3 marker styles (the "|||||||" base section is dropped). The file's own
line ending is used. Review the result: this is wrong for conflicts that change the same lines.

Usage:
  python conflict-keep-both.py FILE [FILE ...] [--dry-run]
"""
import argparse
import re
import sys

HUNK = re.compile(r'^<<<<<<< [^\r\n]*\r?\n(.*?)(?:^\|\|\|\|\|\|\|[^\r\n]*\r?\n.*?)?^=======\r?\n(.*?)^>>>>>>> [^\r\n]*\r?\n',
                  re.S | re.M)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('files', nargs='+')
    parser.add_argument('--dry-run', action='store_true', help='count hunks, change nothing')
    args = parser.parse_args()
    status = 0
    for path in args.files:
        try:
            text = open(path, encoding='utf-8', newline='').read()
        except (OSError, UnicodeDecodeError) as error:
            print(f'{path}: {error}', file=sys.stderr)
            status = 2
            continue
        nl = '\r\n' if '\r\n' in text else '\n'
        count = len(HUNK.findall(text))
        out = HUNK.sub(lambda m: m.group(1).rstrip('\r\n') + nl + nl + m.group(2), text)
        if re.search(r'^(<<<<<<<|>>>>>>>) ', out, re.M):
            print(f'{path}: markers left that this tool could not parse; file unchanged')
            status = 1
            continue
        if count and not args.dry_run:
            open(path, 'w', encoding='utf-8', newline='').write(out)
        print(f'{path}: {count} hunk(s) {"would keep" if args.dry_run else "kept"} both sides')
    return status


if __name__ == '__main__':
    sys.exit(main())
