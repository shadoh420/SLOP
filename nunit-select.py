"""Build a test filter from NUnit 3 results: the tests that passed, failed or whose name ends with a suffix.

Prints a semicolon-separated list of test method names (parameterized cases folded into their method),
the form Unity's -testFilter takes; --regex prints an anchored regular expression of exact full names.

Usage:
  python nunit-select.py RESULTS.xml [MORE.xml ...] (--passed | --failed | --suffix TEXT [TEXT ...]) [--regex]

Exit code 1 when nothing matches (an empty filter would select every test).
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('results', nargs='+')
    pick = parser.add_mutually_exclusive_group(required=True)
    pick.add_argument('--passed', action='store_true')
    pick.add_argument('--failed', action='store_true')
    pick.add_argument('--suffix', nargs='+', help='full names ending with any of these')
    parser.add_argument('--regex', action='store_true', help='print ^(name|name)$ of exact full names instead')
    args = parser.parse_args()
    names = []
    for path in args.results:
        try:
            cases = ET.parse(path).getroot().iter('test-case')
        except (OSError, ET.ParseError) as error:
            sys.exit(f'error: cannot read {path}: {error}')
        for case in cases:
            full, result = case.get('fullname', ''), case.get('result')
            if (args.passed and result == 'Passed') or (args.failed and result == 'Failed') or \
                    (args.suffix and any(full.endswith(s) for s in args.suffix)):
                name = full if args.regex else re.sub(r'\(.*\)$', '', full)
                if name not in names:
                    names.append(name)
    if not names:
        print('no test matched', file=sys.stderr)
        return 1
    print('^(' + '|'.join(re.escape(n) for n in names) + ')$' if args.regex else ';'.join(names))
    return 0


if __name__ == '__main__':
    sys.exit(main())
