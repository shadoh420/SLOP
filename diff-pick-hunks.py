"""Keep only chosen hunks of a single-file unified diff (for example to stage part of a change with git apply).

Usage:
  python diff-pick-hunks.py IN.diff OUT.diff N[,N...]     hunks are numbered from 1 in file order
  python diff-pick-hunks.py IN.diff --list                show each hunk's number and @@ line

The file header (diff/---/+++ lines) is kept. Line endings are kept byte for byte.
"""
import argparse
import re
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('diff')
    parser.add_argument('out', nargs='?')
    parser.add_argument('hunks', nargs='?', help='comma-separated hunk numbers')
    parser.add_argument('--list', action='store_true')
    args = parser.parse_args()
    try:
        data = open(args.diff, 'rb').read()
    except OSError as error:
        sys.exit(f'error: {error}')
    if data.count(b'\n+++ ') + data.startswith(b'+++ ') > 1:
        sys.exit('error: the diff touches more than one file; split it first')
    parts = re.split(rb'(?m)^(?=@@ )', data)
    if len(parts) < 2:
        sys.exit('error: no hunks (@@ lines) in the diff')
    if args.list:
        for i, part in enumerate(parts[1:], 1):
            print(i, part.split(b'\n', 1)[0].decode('utf-8', 'replace').rstrip('\r'))
        return
    if not (args.out and args.hunks):
        parser.error('give OUT and hunk numbers, or --list')
    try:
        keep = {int(n) for n in args.hunks.split(',')}
    except ValueError:
        parser.error(f'hunk numbers must be integers: {args.hunks}')
    if not keep or min(keep) < 1 or max(keep) >= len(parts):
        sys.exit(f'error: the diff has hunks 1..{len(parts) - 1}')
    open(args.out, 'wb').write(parts[0] + b''.join(p for i, p in enumerate(parts) if i in keep))
    print(f'{args.out}: kept hunks {sorted(keep)} of {len(parts) - 1}')


if __name__ == '__main__':
    main()
