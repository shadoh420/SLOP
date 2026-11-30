"""Report or fix line endings: CRLF and bare-LF counts per file, mixed files flagged.

Usage:
  python line-endings.py FILE [FILE ...]                 report: CRLF, LF, verdict (crlf / lf / mixed / none)
  python line-endings.py FILE [FILE ...] --to crlf|lf    rewrite each file with one style (bytes otherwise kept)
  python line-endings.py FILE [FILE ...] --mixed-only    report only mixed files

Exit code 1 when a report finds a mixed file. A lone CR (old Mac style) is not counted or changed.
"""
import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('files', nargs='+')
    parser.add_argument('--to', choices=('crlf', 'lf'))
    parser.add_argument('--mixed-only', action='store_true')
    args = parser.parse_args()
    mixed = 0
    for path in args.files:
        try:
            data = open(path, 'rb').read()
        except OSError as error:
            print(f'{path}: {error}', file=sys.stderr)
            continue
        crlf = data.count(b'\r\n')
        lf = data.count(b'\n') - crlf
        if args.to:
            unified = data.replace(b'\r\n', b'\n')
            fixed = unified.replace(b'\n', b'\r\n') if args.to == 'crlf' else unified
            if fixed != data:
                open(path, 'wb').write(fixed)
                print(f'{path}: now {args.to} ({crlf} CRLF, {lf} LF before)')
            continue
        verdict = 'mixed' if crlf and lf else 'crlf' if crlf else 'lf' if lf else 'none'
        mixed += verdict == 'mixed'
        if not args.mixed_only or verdict == 'mixed':
            print(f'{crlf:7} {lf:7}  {verdict:5}  {path}')
    return 1 if mixed else 0


if __name__ == '__main__':
    sys.exit(main())
