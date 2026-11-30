"""Best whole-pixel shift of a crop between consecutive frames (camera or object jitter between captures).

For each pair of consecutive images, compares the BOX crop of the first with the same-size crop of the
second moved by up to RADIUS pixels in x and y, and prints the unshifted difference and the best shift.

Usage:
  python frame-shift.py --box X0 Y0 X1 Y1 [--radius N] IMAGE IMAGE [IMAGE ...]
  python frame-shift.py --box X0 Y0 X1 Y1 --glob "captures/frame-*.png"

Images are compared in grayscale; they are taken in the order given (or sorted for --glob).
Needs Pillow (pip install pillow).
"""
import argparse
import glob
import sys

try:
    from PIL import Image, ImageChops, ImageStat
except ImportError:
    sys.exit('error: Pillow is required (pip install pillow)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('images', nargs='*')
    parser.add_argument('--glob', help='image file pattern, sorted by name')
    parser.add_argument('--box', type=int, nargs=4, required=True, metavar=('X0', 'Y0', 'X1', 'Y1'))
    parser.add_argument('--radius', type=int, default=6, help='largest shift tried in x and y (default 6)')
    args = parser.parse_args()
    paths = list(args.images) + (sorted(glob.glob(args.glob)) if args.glob else [])
    if len(paths) < 2:
        parser.error('need at least two images')
    if args.radius < 0:
        parser.error('--radius must not be negative')
    x0, y0, x1, y1 = args.box
    r = args.radius
    images = []
    for p in paths:
        try:
            images.append(Image.open(p).convert('L'))
        except OSError as error:
            sys.exit(f'error: cannot read {p}: {error}')
    w, h = images[0].size
    if not (r <= x0 < x1 <= w - r and r <= y0 < y1 <= h - r):
        parser.error(f'box {args.box} must lie at least {r} px inside the {w}x{h} frame')
    for i in range(1, len(images)):
        ref = images[i - 1].crop(args.box)
        diff = lambda dx, dy: ImageStat.Stat(ImageChops.difference(ref, images[i].crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy)))).mean[0]
        best = min((diff(dx, dy), dx, dy) for dx in range(-r, r + 1) for dy in range(-r, r + 1))
        print(f'{paths[i - 1]} -> {paths[i]}: unshifted {diff(0, 0):.2f} best {best[0]:.2f} at dx={best[1]} dy={best[2]}')


if __name__ == '__main__':
    main()
