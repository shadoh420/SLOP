"""Frame-time summary of a PresentMon CSV capture of one process.

Prints FPS and percentiles, counts of long frames per threshold, FPS and worst frame per
second, CPU/GPU busy, the present modes (a "Composed" mode means display-paced timing),
and the spacing of 4 ms frames (a steady spacing points at a periodic cause such as GC).
Reads the frame time from MsBetweenPresents (PresentMon 1.x) or FrameTime (2.x); CPU/GPU busy
columns are used when present.

usage: presentmon-summary.py frames.csv [threshold_ms ...]
"""
import argparse
import csv
import statistics
import sys
from collections import Counter
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('frames', type=Path, help='PresentMon CSV')
    parser.add_argument('thresholds', type=float, nargs='*', default=[2.5, 4, 8, 16], help='long-frame thresholds in ms')
    args = parser.parse_args()
    if not args.frames.is_file():
        parser.error(f'{args.frames} does not exist')
    with args.frames.open(encoding='utf-8-sig', newline='') as source:
        rows = list(csv.DictReader(source))
    if not rows:
        parser.error('the capture is empty')
    col = next((c for c in ('MsBetweenPresents', 'FrameTime', 'msBetweenPresents') if c in rows[0]), None)
    if col is None:
        parser.error('no frame-time column (MsBetweenPresents); is this a PresentMon CSV?')
    cpu = next((c for c in ('CPUBusy', 'MsCPUBusy') if c in rows[0]), None)
    gpu = next((c for c in ('GPUBusy', 'MsGPUBusy', 'MsGPUActive') if c in rows[0]), None)
    times = [float(r[col]) for r in rows if r[col] not in ('', 'NA')]
    ordered = sorted(times)
    pct = lambda p: ordered[min(len(ordered) - 1, int(len(ordered) * p))]
    total = sum(times) / 1000
    print(f'frames={len(times)} seconds={total:.1f} fps={len(times) / total:.0f} median={statistics.median(times):.2f}ms '
          f'p90={pct(.9):.2f} p99={pct(.99):.2f} p99.9={pct(.999):.2f} max={ordered[-1]:.2f}')
    if 'PresentMode' in rows[0]:
        print('present modes: ' + ', '.join(f'{m} {n}' for m, n in Counter(r['PresentMode'] for r in rows).most_common()))
    for threshold in args.thresholds:
        count = sum(1 for t in times if t >= threshold)
        print(f'>= {threshold} ms: {count} ({count / total:.1f}/s)')
    window, acc, frames, worst = [], 0.0, 0, 0.0
    for t in times:
        acc += t; frames += 1; worst = max(worst, t)
        if acc >= 1000:
            window.append((frames, worst)); acc, frames, worst = 0.0, 0, 0.0
    print('per second fps/worst ms: ' + ' '.join(f'{f}/{w:.1f}' for f, w in window))
    if cpu and gpu:
        c = sorted(float(r[cpu]) for r in rows if r[cpu] not in ('', 'NA'))
        g = sorted(float(r[gpu]) for r in rows if r[gpu] not in ('', 'NA'))
        print(f'cpuBusy median={statistics.median(c):.2f} p99={c[int(len(c) * .99)]:.2f}  '
              f'gpuBusy median={statistics.median(g):.2f} p99={g[int(len(g) * .99)]:.2f}')
    clock, long = 0.0, []
    for t in times:
        clock += t
        if t >= 4:
            long.append(clock)
    gaps = [round(b - a) for a, b in zip(long, long[1:])]
    if gaps:
        print(f'4 ms frame gaps (ms) median={statistics.median(gaps)} first 30: {gaps[:30]}')


if __name__ == '__main__':
    sys.exit(main())
