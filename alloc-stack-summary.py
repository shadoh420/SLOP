"""Group managed allocations by the method that made them.

Input: a CSV with the header "allocatedBytesPerFrame,stack". Each row is one call stack, leaf first,
frames joined by " -> "; managed frames look like "Assembly.dll!Namespace.Class.Method()". Export it from
a profiler capture recorded with allocation call stacks. Each output row groups the first DEPTH managed
frames and gives bytes per frame and share.

usage: alloc-stack-summary.py allocations.csv [--depth N] [--top N] [--match TEXT] [--strip PREFIX ...]
"""
import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('allocations', type=Path, help='CSV with header allocatedBytesPerFrame,stack')
    parser.add_argument('--strip', action='append', default=[], help='namespace prefix to drop from frame names (repeatable)')
    parser.add_argument('--depth', type=int, default=1, help='managed frames per group, leaf first (default 1)')
    parser.add_argument('--top', type=int, default=30, help='rows to print (default 30)')
    parser.add_argument('--match', help='print only groups containing this text')
    args = parser.parse_args()
    if not args.allocations.is_file():
        parser.error(f'{args.allocations} does not exist')
    if args.depth < 1 or args.top < 1:
        parser.error('--depth and --top must be positive')
    with args.allocations.open(encoding='utf-8', newline='') as source:
        rows = list(csv.reader(source))
    if not rows or rows[0][:2] != ['allocatedBytesPerFrame', 'stack']:
        parser.error('not an allocations CSV (header allocatedBytesPerFrame,stack)')
    prefixes = sorted(args.strip, key=len, reverse=True)

    def short(frame):
        name = re.sub(r'^.*!', '', frame)
        return next((name[len(p):] for p in prefixes if name.startswith(p)), name)
    sites, total = Counter(), 0.0
    for row in rows[1:]:
        managed = [short(frame) for frame in row[1].split(' -> ') if '!' in frame]
        sites[' <- '.join(managed[:args.depth]) or '(unresolved)'] += float(row[0])
        total += float(row[0])
    print(f'total {total:.0f} B/frame over {len(rows) - 1} stacks')
    shown = 0
    for site, size in sites.most_common():
        if args.match and args.match not in site:
            continue
        print(f'{size:9.0f} {100 * size / total if total else 0:5.1f}%  {site}')
        shown += 1
        if shown >= args.top:
            break


if __name__ == '__main__':
    sys.exit(main())
