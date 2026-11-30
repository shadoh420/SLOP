"""Side-by-side strip of the same crop from several images, scaled with nearest-neighbour (pixels stay sharp).

Usage:
  python crop-compare.py OUT.png --box X0 Y0 X1 Y1 [--scale S] [--gap N] [--vertical] IMAGE [IMAGE ...]

  --scale     enlargement (default 2)
  --gap       magenta pixels between crops (default 4)
  --vertical  stack the crops top to bottom (a strip of one UI area across many frames)
Needs Pillow (pip install pillow).
"""
import argparse
import sys

try:
    from PIL import Image
except ImportError:
    sys.exit('error: Pillow is required (pip install pillow)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('out')
    parser.add_argument('images', nargs='+')
    parser.add_argument('--box', type=int, nargs=4, required=True, metavar=('X0', 'Y0', 'X1', 'Y1'))
    parser.add_argument('--scale', type=float, default=2.0)
    parser.add_argument('--gap', type=int, default=4)
    parser.add_argument('--vertical', action='store_true')
    args = parser.parse_args()
    if args.scale <= 0 or args.gap < 0:
        parser.error('--scale must be positive and --gap not negative')
    x0, y0, x1, y1 = args.box
    crops = []
    for p in args.images:
        try:
            im = Image.open(p).convert('RGB')
        except OSError as error:
            sys.exit(f'error: cannot read {p}: {error}')
        if not (0 <= x0 < x1 <= im.width and 0 <= y0 < y1 <= im.height):
            sys.exit(f'error: box {args.box} is outside {p} ({im.width}x{im.height})')
        c = im.crop(args.box)
        crops.append(c.resize((max(1, round(c.width * args.scale)), max(1, round(c.height * args.scale))), Image.NEAREST))
    along = sum(c.height if args.vertical else c.width for c in crops) + args.gap * (len(crops) - 1)
    sheet = Image.new('RGB', (crops[0].width, along) if args.vertical else (along, crops[0].height), (255, 0, 255))
    pos = 0
    for c in crops:
        sheet.paste(c, (0, pos) if args.vertical else (pos, 0))
        pos += (c.height if args.vertical else c.width) + args.gap
    sheet.save(args.out)
    print(f'{args.out}: {len(crops)} crops, {sheet.width}x{sheet.height}')


if __name__ == '__main__':
    main()
