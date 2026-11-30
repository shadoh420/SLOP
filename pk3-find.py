"""Find which archives (.pk3/.zip) under folders hold a member, or a map's BSP.

Usage:
  python pk3-find.py TEXT FOLDER [FOLDER ...]          members whose path contains TEXT (case-insensitive)
  python pk3-find.py --map NAME FOLDER [FOLDER ...]    archives holding maps/NAME.bsp, with size and SHA-256

Folders are searched recursively. Unreadable archives are reported, not skipped silently.
"""
import argparse
import hashlib
import os
import sys
import zipfile


def archives(folders):
    for root in folders:
        if not os.path.isdir(root):
            sys.exit(f'error: no such folder: {root}')
        for folder, _, files in os.walk(root):
            for name in sorted(files):
                if name.lower().endswith(('.pk3', '.zip')):
                    yield os.path.join(folder, name)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('text', nargs='?', help='text to find in member paths')
    parser.add_argument('folders', nargs='+')
    parser.add_argument('--map', help='find maps/<MAP>.bsp instead of TEXT')
    args = parser.parse_args()
    if bool(args.text) == bool(args.map):
        if args.map and args.text:  # with --map, the first positional is a folder
            args.folders.insert(0, args.text)
        else:
            parser.error('give TEXT or --map NAME')
    needle = f'maps/{args.map.lower()}.bsp' if args.map else args.text.lower().replace('\\', '/')
    found = 0
    for path in archives(args.folders):
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    name = info.filename.lower()
                    if (name == needle) if args.map else (needle in name):
                        found += 1
                        if args.map:
                            print(f'{path}: {info.filename} {info.file_size} bytes sha256 {hashlib.sha256(z.read(info)).hexdigest()}')
                        else:
                            print(f'{path}: {info.filename} ({info.file_size} bytes)')
        except (OSError, zipfile.BadZipFile) as error:
            print(f'{path}: unreadable ({error})', file=sys.stderr)
    print(f'{found} match(es)', file=sys.stderr)
    return 0 if found else 1


if __name__ == '__main__':
    sys.exit(main())
