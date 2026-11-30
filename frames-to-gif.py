"""Animated GIF from numbered image frames, with optional captions burned in at the bottom.

Captions file: one "FRAME<TAB>TEXT" line per caption; each caption shows from its frame number until the next.
Frames are taken in name order; a frame's number is the last run of digits in its file name.

Usage:
  python frames-to-gif.py FRAMES_DIR OUT.gif [--pattern "*.png"] [--width 720] [--delay 100] [--hold-last 2000]
                          [--captions captions.txt] [--font path/to/font.ttf]

  --delay      milliseconds per frame (default 100); --hold-last: the last frame's time (default 2000)
  --font       a TrueType font for captions (default: Pillow's built-in font)
Needs Pillow (pip install pillow).
"""
import argparse
import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit('error: Pillow is required (pip install pillow)')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('frames', type=Path)
    parser.add_argument('out', type=Path)
    parser.add_argument('--pattern', default='*.png')
    parser.add_argument('--width', type=int, default=720)
    parser.add_argument('--delay', type=int, default=100)
    parser.add_argument('--hold-last', type=int, default=2000)
    parser.add_argument('--captions', type=Path)
    parser.add_argument('--font')
    args = parser.parse_args()
    paths = sorted(args.frames.glob(args.pattern))
    if not paths:
        sys.exit(f'error: no {args.pattern} files in {args.frames}')
    if args.width < 16 or args.delay < 10 or args.hold_last < 10:
        parser.error('--width must be at least 16 and the delays at least 10 ms')
    captions, n = [], 0
    if args.captions:
        try:
            for n, line in enumerate(args.captions.read_text(encoding='utf-8').splitlines(), 1):
                if line.strip():
                    start, _, text = line.partition('\t')
                    captions.append((int(start), text))
        except (OSError, ValueError) as error:
            sys.exit(f'error: captions file line {n}: expected FRAME<TAB>TEXT ({error})')
        captions.sort()
    size = max(14, args.width // 34)
    try:
        font = ImageFont.truetype(args.font, size) if args.font else ImageFont.load_default(size)
    except OSError as error:
        sys.exit(f'error: cannot load font {args.font}: {error}')
    frames = []
    for path in paths:
        digits = re.findall(r'\d+', path.stem)
        number = int(digits[-1]) if digits else 0
        text = next((c for start, c in reversed(captions) if start <= number), '')
        im = Image.open(path).convert('RGB')
        im = im.resize((args.width, max(1, round(im.height * args.width / im.width))), Image.LANCZOS)
        if text:
            draw = ImageDraw.Draw(im, 'RGBA')
            box = draw.textbbox((0, 0), text, font=font)
            pad = max(2, args.width // 60)
            w, h = box[2] - box[0], box[3] - box[1]
            x, y = (args.width - w) // 2, im.height - h - 3 * pad
            draw.rounded_rectangle((x - pad, y - pad, x + w + pad, y + h + pad + box[1]), radius=pad, fill=(0, 0, 0, 160))
            draw.text((x, y), text, font=font, fill=(255, 255, 255))
        frames.append(im.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG))
    durations = [args.delay] * len(frames)
    durations[-1] = args.hold_last
    frames[0].save(args.out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
    print(f'{args.out}: {len(frames)} frames, {args.out.stat().st_size / 1e6:.1f} MB')


if __name__ == '__main__':
    main()
