"""Print the hierarchy path (Root/Child/Object) of objects in a Unity text scene or prefab, by fileID.

Give the fileID of a GameObject or of any of its components (the number after '&' in '--- !u!N &ID').
Needs Force Text serialization (YAML assets).

Usage:
  python unity-scene-path.py SCENE.unity|PREFAB.prefab FILEID [FILEID ...]
"""
import argparse
import re
import sys

DOC = re.compile(r'--- !u!(\d+) &(\d+)[^\n]*\n(.*?)(?=\n--- |\Z)', re.S)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('scene')
    parser.add_argument('ids', nargs='+')
    args = parser.parse_args()
    try:
        text = open(args.scene, encoding='utf-8').read()
    except (OSError, UnicodeDecodeError) as error:
        sys.exit(f'error: cannot read {args.scene} as a text asset ({error})')
    docs = {m.group(2): m.group(3) for m in DOC.finditer(text)}
    if not docs:
        sys.exit(f'error: no YAML objects in {args.scene}; is the project on Force Text serialization?')

    def game_object(i):
        m = re.search(r'm_GameObject: \{fileID: (\d+)\}', docs.get(i, ''))
        return m.group(1) if m else i

    def name(g):
        m = re.search(r'm_Name: (.*)', docs.get(g, ''))
        return m.group(1).strip() if m else '?'

    def transform(g):
        return next((c for c in re.findall(r'component: \{fileID: (\d+)\}', docs.get(g, '')) if 'm_Father' in docs.get(c, '')), None)

    def path(i):
        g, parts, seen = game_object(i), [], set()
        while g and g not in seen:
            seen.add(g)
            parts.append(name(g))
            t = transform(g)
            father = re.search(r'm_Father: \{fileID: (\d+)\}', docs.get(t, '')) if t else None
            if not father or father.group(1) == '0':
                break
            g = game_object(father.group(1))
        return '/'.join(reversed(parts))

    missing = 0
    for i in args.ids:
        if i not in docs:
            print(f'{i} (no object with this fileID)')
            missing += 1
        else:
            print(i, path(i))
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main())
