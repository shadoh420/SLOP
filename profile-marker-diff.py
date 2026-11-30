"""Compare the per-thread profiler markers of two captures (before -> after), largest increase first.

Input: one CSV per capture with the columns marker, inclusiveMsPerFrame, calls (maxCallMs optional),
one row per marker; marker is "<thread>/<name>", for example "Main Thread/PlayerLoop". The PlayerLoop
row's call count is taken as the frame count, so "calls/f" (calls per frame) compares captures of
different lengths. This matches a Unity Profiler export; any profiler with these columns works.

Usage:
  python profile-marker-diff.py BEFORE.csv AFTER.csv [--top N] [--min MS] [--filter TEXT] [--thread NAME]

  --top N       rows to print (default 40; 0 = all)
  --min MS      skip markers under this inclusive ms a frame in both captures (default 0.05)
  --filter TEXT only markers whose path contains TEXT
  --thread NAME thread prefix (default "Main Thread")
"""
import argparse
import csv
import sys


def load(path, thread):
    prefix = thread.rstrip('/') + '/'
    try:
        with open(path, encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f)
            missing = {'marker', 'inclusiveMsPerFrame', 'calls'} - set(reader.fieldnames or ())
            if missing:
                sys.exit(f'error: {path} is not a profiler marker CSV (missing {", ".join(sorted(missing))})')
            rows = {}
            for r in reader:
                marker = r['marker'].strip('/')
                if marker.startswith(prefix):
                    rows[marker[len(prefix):]] = (float(r['inclusiveMsPerFrame']), float(r.get('maxCallMs') or 0), int(float(r['calls'])))
    except FileNotFoundError:
        sys.exit(f'error: no such file: {path}')
    if not rows:
        sys.exit(f'error: no "{thread}" markers in {path}')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('before')
    parser.add_argument('after')
    parser.add_argument('--top', type=int, default=40)
    parser.add_argument('--min', type=float, default=0.05)
    parser.add_argument('--filter', default='')
    parser.add_argument('--thread', default='Main Thread')
    args = parser.parse_args()
    a, b = load(args.before, args.thread), load(args.after, args.thread)
    zero = (0.0, 0.0, 0)
    frames_a, frames_b = a.get('PlayerLoop', zero), b.get('PlayerLoop', zero)
    print(f'PlayerLoop: before {frames_a[0]:.3f} ms, after {frames_b[0]:.3f} ms a frame ({frames_b[0] - frames_a[0]:+.3f})')
    keys = [k for k in set(a) | set(b) if args.filter in k and max(a.get(k, zero)[0], b.get(k, zero)[0]) >= args.min]
    keys.sort(key=lambda k: (b.get(k, zero)[0] - a.get(k, zero)[0], k), reverse=True)
    if args.top:
        keys = keys[:args.top]
    # calls a frame, so captures of different lengths compare (PlayerLoop runs once a frame)
    per_a, per_b = max(1, frames_a[2]), max(1, frames_b[2])
    print(f'{"delta":>8} {"before":>8} {"after":>8} {"max ms":>7} {"calls/f":>15}  marker')
    for k in keys:
        x, y = a.get(k, zero), b.get(k, zero)
        calls = f'{x[2] / per_a:.1f}->{y[2] / per_b:.1f}'
        print(f'{y[0] - x[0]:+8.3f} {x[0]:8.3f} {y[0]:8.3f} {y[1]:7.2f} {calls:>15}  {k.split("!")[-1][:120]}')


if __name__ == '__main__':
    main()
