"""List or extract a Darkstar engine PVOL volume (Starsiege, Tribes 1 .vol files).

Usage:
  python darkstar-vol.py VOLUME.vol                 list: name, size, compression type
  python darkstar-vol.py VOLUME.vol --extract DIR   write the uncompressed entries into DIR

Only uncompressed entries (type 0) are extracted; compressed ones are listed and skipped. Entry names
are written as plain file names in DIR: a name with a path separator or ".." is refused.
"""
import argparse
import os
import struct
import sys


def entries(data):
    if data[:4] != b'PVOL':
        raise ValueError('not a PVOL volume')
    foot = struct.unpack_from('<I', data, 4)[0]
    if data[foot:foot + 4] != b'vols':
        raise ValueError('no "vols" name block')
    size = struct.unpack_from('<I', data, foot + 4)[0]
    names = data[foot + 8:foot + 8 + size]
    i = data.find(b'voli', foot + 8 + size)  # the name block is padded
    if i < 0:
        raise ValueError('no "voli" index block')
    for k in range(struct.unpack_from('<I', data, i + 4)[0] // 17):
        _, name_at, offset, length, kind = struct.unpack_from('<IIIIB', data, i + 8 + 17 * k)
        yield names[name_at:names.index(b'\0', name_at)].decode('latin-1'), offset, length, kind


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('volume')
    parser.add_argument('--extract', metavar='DIR')
    args = parser.parse_args()
    try:
        data = open(args.volume, 'rb').read()
        items = list(entries(data))
    except (OSError, ValueError, struct.error) as error:
        sys.exit(f'error: {args.volume}: {error}')
    skipped = 0
    for name, offset, length, kind in items:
        print(f'{name} {length} type {kind}')
        if not args.extract:
            continue
        if kind != 0:
            skipped += 1
            continue
        if os.path.basename(name) != name or name in ('', '.', '..') or '/' in name or '\\' in name:
            sys.exit(f'error: refusing unsafe entry name {name!r}')
        if data[offset:offset + 4] != b'VBLK':
            sys.exit(f'error: {name}: no VBLK header at {offset:#x}')
        os.makedirs(args.extract, exist_ok=True)
        with open(os.path.join(args.extract, name), 'wb') as out:
            out.write(data[offset + 8:offset + 8 + length])
    if args.extract:
        print(f'{len(items) - skipped} extracted, {skipped} compressed entries skipped')


if __name__ == '__main__':
    main()
