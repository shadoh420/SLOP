"""Print the failure message and project stack frames of failed tests in an NUnit 3 results XML.

Shows why each test failed without opening the XML or the full log. Works on any NUnit 3 XML;
the default stack filter suits Unity (-runTests -testResults), whose own code lives under Assets/.

Usage:
  python nunit-failures.py <results.xml> [name ...] [--lines N] [--all-frames] [--by-class]

  name          only tests whose name or full name contains this text (default: every failed test)
  --lines N     message lines to print per test (default 6)
  --all-frames  print every stack frame, not only frames in files under an Assets/ folder
  --by-class    one line per test class instead: failure count and its first failure's first message line
                (triage for a broad run with many failures)
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict

FRAME = re.compile(r'at (?P<method>.+?) (?:\[0x[0-9a-f]+\] )?in (?P<file>[^\r\n]+?):(?P<line>\d+)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('results', help='NUnit 3 results XML')
    parser.add_argument('names', nargs='*', help='only tests whose name contains one of these')
    parser.add_argument('--lines', type=int, default=6, help='message lines per test (default 6)')
    parser.add_argument('--all-frames', action='store_true', help='print every stack frame, not only Assets/ ones')
    parser.add_argument('--by-class', action='store_true', help='one line per test class: failure count and first message line')
    args = parser.parse_args()
    if args.lines < 1:
        parser.error('--lines must be at least 1')
    try:
        root = ET.parse(args.results).getroot()
    except FileNotFoundError:
        sys.exit(f'error: no such results file: {args.results}')
    except ET.ParseError as error:
        sys.exit(f'error: not a readable results XML ({error}): {args.results}')

    failed = [case for case in root.iter('test-case') if case.get('result') == 'Failed']
    if args.names:
        failed = [case for case in failed if any(n in case.get('name', '') or n in case.get('fullname', '') for n in args.names)]
    if not failed:
        print('no failed test' + (' matching ' + ', '.join(args.names) if args.names else ''))
        return
    if args.by_class:
        classes = defaultdict(list)
        for case in failed:
            # drop the trailing ".Method(args)" only, so a parameterized fixture "Ns.Fixture(1)" keeps its name
            classes[re.sub(r'\.[^.()]+(\(.*\))?$', '', case.get('fullname', ''))].append(case)
        for name, cases in sorted(classes.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            first = ((cases[0].findtext('failure/message') or '').strip().splitlines() or [''])[0]
            print(f'{len(cases):4d}  {name}\n      {first[:200]}')
        print(f'{len(failed)} failed in {len(classes)} classes')
        return
    for case in failed:
        print(f"== {case.get('fullname')} ({float(case.get('duration', 0)):.1f} s)")
        failure = case.find('failure')
        message = (failure.findtext('message') if failure is not None else '') or ''
        for line in message.strip().splitlines()[:args.lines]:
            print('   ' + line.strip())
        stack = (failure.findtext('stack-trace') if failure is not None else '') or ''
        for match in FRAME.finditer(stack):
            path = match.group('file').replace('\\', '/')
            if not args.all_frames and '/Assets/' not in path:
                continue
            short = path[path.find('/Assets/') + 1:] if '/Assets/' in path else path.rsplit('/', 1)[-1]
            print(f"   at {short}:{match.group('line')}  {match.group('method')[-100:]}")


if __name__ == '__main__':
    main()
