"""Alpha and brightness statistics of images inside a ZIP (or pk3), without extracting them.

Name each member by its full path, or by its file name when that is unique in the archive; give no
names to report every image. Per image: mode, size, whether it has transparency, alpha min/mean/max,
the count of pixels with any alpha, and the mean brightest channel.

Usage:
  python zip-image-stats.py ARCHIVE.zip [MEMBER ...]

Needs Pillow (pip install pillow). Exit code 1 when a named member is missing or ambiguous.
"""
import argparse
import io
import sys
import zipfile

try:
    from PIL import Image
except ImportError:
    sys.exit('error: Pillow is required (pip install pillow)')

EXTS = ('.png', '.tga', '.jpg', '.jpeg', '.bmp', '.gif')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('archive')
    parser.add_argument('members', nargs='*')
    args = parser.parse_args()
    try:
        z = zipfile.ZipFile(args.archive)
    except (OSError, zipfile.BadZipFile) as error:
        sys.exit(f'error: cannot open {args.archive}: {error}')
    names = [n for n in z.namelist() if not n.endswith('/')]
    full = {n.lower(): n for n in names}
    by_base = {}
    for n in names:
        by_base.setdefault(n.lower().rsplit('/', 1)[-1], []).append(n)
    wanted, status = [], 0
    for want in args.members or [n for n in names if n.lower().endswith(EXTS)]:
        many = by_base.get(want.lower(), [])
        hit = full.get(want.lower().replace('\\', '/')) or (many[0] if len(many) == 1 else None)
        if hit is None:
            print(f'{want}: ' + (f'ambiguous, {len(many)} members: {", ".join(many[:5])}' if many else 'not in the archive'))
            status = 1
            continue
        wanted.append(hit)
    for n in wanted:
        try:
            im = Image.open(io.BytesIO(z.read(n)))
            im.load()
        except Exception as error:  # Pillow raises several types for bad data
            print(f'{n}: not a readable image ({error})')
            status = 1
            continue
        rgba = im.convert('RGBA')
        alpha = rgba.getchannel('A')
        hist = alpha.histogram()
        count = rgba.width * rgba.height
        mean_alpha = sum(v * c for v, c in enumerate(hist)) / count
        brightest = sum(max(p[:3]) for p in rgba.getdata()) / count
        print(f'{n}: {im.mode} {im.width}x{im.height} transparency={"transparency" in im.info or "A" in im.getbands()} '
              f'alpha min/mean/max {alpha.getextrema()[0]}/{mean_alpha:.1f}/{alpha.getextrema()[1]} '
              f'alpha>0 {count - hist[0]} brightest-channel mean {brightest:.1f}')
    return status


if __name__ == '__main__':
    sys.exit(main())
