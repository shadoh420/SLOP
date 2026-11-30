"""Same-camera before/after comparison of images: mean and max per-pixel RGB difference, whole frame or a box.

Give two images, or two folders whose same-named images are compared. --out writes a strip per
pair (before | after | difference x gain) for the visual review the numbers do not replace.
Alpha is ignored: images are compared as RGB.

Usage:
  python frame-diff.py BEFORE.png AFTER.png [--box X0 Y0 X1 Y1] [--threshold T] [--out DIR] [--gain G]
  python frame-diff.py BEFORE_DIR AFTER_DIR [same options]

  --box        compare only this pixel rectangle (x0 y0 inclusive, x1 y1 exclusive)
  --threshold  also report the share of pixels whose largest channel difference exceeds T (default 16)
  --out DIR    write <image name>-compare.png strips into DIR (created if missing)
  --gain G     brighten the difference image by G in the strip (default 4)

Columns: mean |diff| per channel (0-255, RGB average), max |diff|, share over threshold.
Needs Pillow (pip install pillow). Images of different sizes are an error (not a same-camera pair).
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:
    sys.exit('error: Pillow is required (pip install pillow)')

EXTS = {'.png', '.jpg', '.jpeg', '.bmp', '.tga'}


def compare(a_path, b_path, args):
    a, b = Image.open(a_path).convert('RGB'), Image.open(b_path).convert('RGB')
    if a.size != b.size:
        raise ValueError(f'size differs: {a.size} vs {b.size}')
    if args.box:
        x0, y0, x1, y1 = args.box
        if not (0 <= x0 < x1 <= a.width and 0 <= y0 < y1 <= a.height):
            raise ValueError(f'box {args.box} outside the {a.width}x{a.height} frame')
        a, b = a.crop(args.box), b.crop(args.box)
    diff = ImageChops.difference(a, b)
    mean = sum(ImageStat.Stat(diff).mean) / 3
    peak = max(hi for _, hi in diff.getextrema())
    largest = ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]), diff.split()[2])
    over = sum(largest.point(lambda v: 255 if v > args.threshold else 0).histogram()[255:]) / (largest.width * largest.height)
    if args.out:
        strip = Image.new('RGB', (a.width * 3, a.height))
        strip.paste(a, (0, 0))
        strip.paste(b, (a.width, 0))
        strip.paste(diff.point(lambda v: min(255, int(v * args.gain))), (a.width * 2, 0))
        strip.save(args.out / f'{Path(a_path).name}-compare.png')  # full name: shot.jpg and shot.png get separate strips
    return mean, peak, over


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--box', type=int, nargs=4, metavar=('X0', 'Y0', 'X1', 'Y1'))
    parser.add_argument('--threshold', type=int, default=16)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--gain', type=float, default=4.0)
    args = parser.parse_args()
    for p in (args.before, args.after):
        if not p.exists():
            parser.error(f'no such file or folder: {p}')
    if args.before.is_dir() != args.after.is_dir():
        parser.error('give two images or two folders')
    if args.before.is_dir():
        names = {p.name for p in args.before.iterdir() if p.suffix.lower() in EXTS}
        after_names = {p.name for p in args.after.iterdir() if p.suffix.lower() in EXTS}
        pairs = [(args.before / n, args.after / n) for n in sorted(names & after_names)]
        unmatched = len(names ^ after_names)
        if not pairs:
            sys.exit('error: no same-named images in both folders')
    else:
        pairs, unmatched = [(args.before, args.after)], 0
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    print(f'{"mean":>7} {"max":>4} {"over":>7}  image' + (f'  (box {args.box})' if args.box else ''))
    failed = 0
    for a, b in pairs:
        try:
            mean, peak, over = compare(a, b, args)
            print(f'{mean:7.2f} {peak:4d} {over:7.2%}  {a.name}')
        except (ValueError, OSError) as error:
            failed += 1
            print(f'  error  {a.name}: {error}')
    if unmatched:
        print(f'{unmatched} image(s) are in only one of the two folders')
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
