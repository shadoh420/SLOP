"""Labelled contact sheet: a grid of images, each resized to a square tile with its label above it.

Usage:
  python image-label-sheet.py OUT.png LABEL=IMAGE [LABEL=IMAGE ...] [--size PX] [--columns N]

  --size     tile edge in pixels (default 256; images are stretched to a square)
  --columns  tiles per row (default 4)
Needs Pillow (pip install pillow).
"""
import argparse
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit('error: Pillow is required (pip install pillow)')

LABEL_HEIGHT = 20


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('out')
    parser.add_argument('items', nargs='+', metavar='LABEL=IMAGE')
    parser.add_argument('--size', type=int, default=256)
    parser.add_argument('--columns', type=int, default=4)
    args = parser.parse_args()
    if args.size < 8 or args.columns < 1:
        parser.error('--size must be at least 8 and --columns at least 1')
    bad = [a for a in args.items if '=' not in a or not a.split('=', 1)[1]]
    if bad:
        parser.error(f'expected LABEL=IMAGE, got: {" ".join(bad)}')
    items = [a.split('=', 1) for a in args.items]
    cols = min(args.columns, len(items))
    rows = (len(items) + cols - 1) // cols
    s = args.size
    sheet = Image.new('RGB', (s * cols, (s + LABEL_HEIGHT) * rows), 'white')
    draw = ImageDraw.Draw(sheet)
    for i, (label, path) in enumerate(items):
        try:
            im = Image.open(path).convert('RGB').resize((s, s))
        except OSError as error:
            sys.exit(f'error: cannot read {path}: {error}')
        x, y = (i % cols) * s, (i // cols) * (s + LABEL_HEIGHT)
        sheet.paste(im, (x, y + LABEL_HEIGHT))
        draw.text((x + 4, y + 4), label, fill='black')
    sheet.save(args.out)
    print(f'{args.out}: {len(items)} tiles, {sheet.width}x{sheet.height}')


if __name__ == '__main__':
    main()
