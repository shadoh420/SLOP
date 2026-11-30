"""Size, SHA-256, channels, sample rate, sample count and length of Ogg Vorbis files inside a ZIP (or pk3).

Name each member by its full path, or by its file name when that is unique; give no names to report
every .ogg member. Reads the Vorbis identification header and the last page's granule position.

Usage:
  python zip-vorbis-info.py ARCHIVE.zip [MEMBER.ogg ...]

Exit code 1 when a member is missing, ambiguous or not Ogg Vorbis.
"""
import argparse
import hashlib
import struct
import sys
import zipfile


def vorbis(data):
    """(channels, rate, samples) or an error string."""
    if data[:4] != b'OggS':
        return 'not an Ogg file'
    i = data.find(b'\x01vorbis')
    if i < 0 or len(data) < i + 16:
        return 'no Vorbis identification header'
    channels, rate = data[i + 11], struct.unpack_from('<I', data, i + 12)[0]
    last = data.rfind(b'OggS')
    if last + 14 > len(data):
        return 'truncated last page'
    samples = struct.unpack_from('<q', data, last + 6)[0]
    return channels, rate, samples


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
    status = 0
    for want in args.members or [n for n in names if n.lower().endswith('.ogg')]:
        many = by_base.get(want.lower(), [])
        hit = full.get(want.lower().replace('\\', '/')) or (many[0] if len(many) == 1 else None)
        if hit is None:
            print(f'{want}: ' + (f'ambiguous, {len(many)} members' if many else 'not in the archive'))
            status = 1
            continue
        data = z.read(hit)
        info = vorbis(data)
        if isinstance(info, str):
            print(f'{hit}: {info}')
            status = 1
            continue
        channels, rate, samples = info
        print(f'{hit}: {len(data)} bytes sha256 {hashlib.sha256(data).hexdigest()} channels {channels} rate {rate} '
              f'samples {samples} ({samples / rate if rate else 0:.2f} s)')
    return status


if __name__ == '__main__':
    sys.exit(main())
