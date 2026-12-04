"""Per-frame OpenGL call counts from apitrace traces, for one capture or two side by side.

Counts, for each frame: draw calls (glBegin, glDrawArrays, glDrawElements, glCallList...),
vertices (glVertex* calls plus the count of array draws), texture uploads (glTexImage*,
glTexSubImage*, glCopyTex*, glCompressedTex*), uploaded texels and blob bytes, and
glBindTexture calls. Frames end at a swap call (wglSwapBuffers, SwapBuffers, glXSwapBuffers,
eglSwapBuffers); calls after the last swap are ignored.

A frame-rate drop with more draws or vertices a frame points at geometry (LOD); one with more
texture uploads a frame points at a texture cache that is rebuilt every frame.

Input is an apitrace .trace file (apitrace must be on PATH, or give --apitrace), a text file
made by "apitrace dump --color=never", or - for that text on stdin. The text is read line by
line, so large traces are fine. Capture both traces at the same place and camera.

Usage:
  python apitrace-frame-stats.py BEFORE.trace [AFTER.trace] [--skip N] [--apitrace PATH]

  --skip N         ignore the first N frames of each capture (loading); default 0
  --apitrace PATH  the apitrace executable; default "apitrace"
"""
import argparse
import re
import statistics
import subprocess
import sys

CALL = re.compile(r'\s*\d+\s.*?\b([A-Za-z_]\w*)\(')
SWAP = re.compile(r'(wgl|glX|egl)?Swap(Layer)?Buffers$')
DRAW = re.compile(r'gl(Begin|(Multi)?Draw\w*|CallLists?)$')
UPLOAD = re.compile(r'gl(Tex(Sub)?Image[123]D|CopyTex(Sub)?Image[123]D|CompressedTex(Sub)?Image[123]D)\w*$')
COUNT = re.compile(r'\bcount = (\d+)')
SIZE = re.compile(r'\b(width|height|depth) = (\d+)')
BLOB = re.compile(r'blob\((\d+)\)')
GREP = 'SwapBuffers|SwapLayerBuffers|glBegin|glDraw|glMultiDraw|glCallList|glVertex[0-9]|glTex(Sub)?Image|glCopyTex|glCompressedTex|glBindTexture'
METRICS = ('draws', 'vertices', 'uploads', 'texels', 'bytes', 'binds')


def frames(lines):
    """Yields one dict of counts per frame."""
    cur = dict.fromkeys(METRICS, 0)
    for line in lines:
        m = CALL.match(line)
        if not m:
            continue
        name = m.group(1)
        if SWAP.match(name):
            yield cur
            cur = dict.fromkeys(METRICS, 0)
        elif DRAW.match(name):
            cur['draws'] += 1
            c = COUNT.search(line)
            if c and 'Draw' in name:
                cur['vertices'] += int(c.group(1))
        elif name.startswith('glVertex') and name[8:9].isdigit():
            cur['vertices'] += 1
        elif UPLOAD.match(name):
            cur['uploads'] += 1
            texels = 1
            for _, v in SIZE.findall(line):
                texels *= int(v)
            cur['texels'] += texels
            cur['bytes'] += sum(int(b) for b in BLOB.findall(line))
        elif name == 'glBindTexture':
            cur['binds'] += 1


def load(path, apitrace, skip):
    if path == '-':
        result = list(frames(sys.stdin))
    elif path.lower().endswith('.trace'):
        cmd = [apitrace, 'dump', '--color=never', f'--grep={GREP}', path]
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, errors='replace')
        except OSError as e:
            sys.exit(f'cannot run {apitrace}: {e}. Give --apitrace, or pass a saved dump text file.')
        result = list(frames(proc.stdout))
        if proc.wait():
            if not result:
                sys.exit(f'apitrace dump failed on {path} (exit {proc.returncode})')
            print(f'warning: apitrace dump exited {proc.returncode} on {path} (a cut-off trace?); '
                  f'using the {len(result)} frames read', file=sys.stderr)
    else:
        try:
            with open(path, encoding='utf-8', errors='replace') as f:
                result = list(frames(f))
        except OSError as e:
            sys.exit(f'cannot read {path}: {e}')
    if not result:
        sys.exit(f'{path}: no swap calls found, so no frames. Is this an OpenGL apitrace dump?')
    result = result[skip:]
    if not result:
        sys.exit(f'{path}: --skip {skip} leaves no frames')
    if not any(f['draws'] or f['vertices'] or f['uploads'] for f in result):
        sys.exit(f'{path}: {len(result)} frames but no draw or upload calls recognised; the dump format may differ')
    return result


def stats(rows, key, skip):
    values = sorted(r[key] for r in rows)
    worst = skip + max(range(len(rows)), key=lambda i: rows[i][key])  # frame number in the whole capture
    p99 = values[min(len(values) - 1, int(len(values) * 0.99))]
    return f'{num(statistics.median(values)):>10} {p99:>10} {values[-1]:>10} @{worst:<5}'


def num(v):
    return f'{v:.0f}' if v == int(v) else f'{v:.1f}'


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('traces', nargs='+', help='one or two .trace files or dump text files')
    parser.add_argument('--skip', type=int, default=0, help='frames to ignore at the start')
    parser.add_argument('--apitrace', default='apitrace', help='apitrace executable')
    args = parser.parse_args()
    if len(args.traces) > 2:
        parser.error('give one or two traces')
    if args.skip < 0:
        parser.error('--skip must be 0 or more')
    captures = [load(p, args.apitrace, args.skip) for p in args.traces]
    for i, path in enumerate(args.traces):
        print(f'capture {i + 1}: {path} ({len(captures[i])} frames after --skip {args.skip})')
    head = f'{"median":>10} {"p99":>10} {"max":>10} {"@frame":<6}'
    print(f'{"per frame":<10} ' + ' | '.join(head for _ in captures))
    for key in METRICS:
        print(f'{key:<10} ' + ' | '.join(stats(c, key, args.skip) for c in captures))
    if len(captures) == 2:
        for key in METRICS:
            a, b = (statistics.median(r[key] for r in c) for c in captures)
            if a != b:
                print(f'{key}: median {num(a)} -> {num(b)}' + (f' ({b / a:.2f}x)' if a else ''))


if __name__ == '__main__':
    main()
