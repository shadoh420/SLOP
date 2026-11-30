"""Inspect Tribes 1 mission (.mis) files as text: terrain physics, mission type, globals and object inventory.

  summary  one TSV row per mission: type, .dsc type, team score limit, SimTerrain contGravity/contDrag/
           contHeight, terrain file and type, spawn buy list (stock contGravity is "0 0 -20", contDrag "0")
  globals  one TSV row per column-0 global assignment ($Name = value;) in each mission
  objects  per mission: instant objects by class and dataBlock (SimGroup/SimSet and Marker left out)
  tree     per mission: the group tree (SimGroup, TeamGroup, ...) with each object's class, name and dataBlock

Usage:
  python tribes-mis-inspect.py summary MISSION.mis|FOLDER [...] > missions.tsv
  python tribes-mis-inspect.py globals MISSION.mis|FOLDER [...] > globals.tsv
  python tribes-mis-inspect.py objects MISSION.mis|FOLDER [...]
  python tribes-mis-inspect.py tree    MISSION.mis [--markers]

Text only: the parser reads 'instant <Class> "<name>" {' blocks and 'key = "value";' fields. It does not run
script, so values built by script code at load time are not seen.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

GLOBAL = re.compile(r'^(\$[\w:]+(?:\[[^\]]*\])?)\s*=\s*([^;]*);', re.M)


def field(block, name):
    m = re.search(r'\b' + name + r'\s*=\s*"([^"]*)"', block, re.I)
    return m.group(1) if m else ''


def missions(items):
    out = []
    for item in items:
        p = Path(item)
        if p.is_dir():
            out += sorted(f for f in p.iterdir() if f.suffix.lower() == '.mis' and f.is_file())
        elif p.is_file():
            out.append(p)
        else:
            sys.exit(f'error: no such file or folder: {item}')
    if not out:
        sys.exit('error: no .mis files found')
    return out


def summary(path):
    text = path.read_text(errors='replace')
    terrain = re.search(r'SimTerrain\s+"[^"]*"\s*\{(.*?)\};', text, re.S | re.I)
    block = terrain.group(1) if terrain else ''
    mtype = re.search(r'\$Game::missionType\s*=\s*"?([^";]*)"?;', text, re.I)
    dsc = path.with_suffix('.dsc')
    dtype = re.search(r'\$MDESC::Type\s*=\s*"([^"]*)"', dsc.read_text(errors='replace'), re.I) if dsc.is_file() else None
    globs = GLOBAL.findall(text)
    values = {k.lower(): v.strip() for k, v in globs}
    buy = ' '.join(v.strip().strip('"') for k, v in globs if k.lower().startswith('$spawnbuylist'))
    return [path.name, mtype.group(1) if mtype else '', dtype.group(1) if dtype else '', values.get('$teamscorelimit', ''),
            field(block, 'contGravity'), field(block, 'contDrag'), field(block, 'contHeight'), field(block, 'tedFileName'),
            field(block, 'terrainType'), 'yes' if terrain else 'no', buy]


def objects(path):
    text = path.read_text(errors='replace')
    counts = Counter()
    heads = list(re.finditer(r'instant\s+(\w+)\s+"([^"]*)"\s*\{', text))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        body = text[m.end():end].split('};')[0]
        if m.group(1) in ('SimGroup', 'SimSet', 'Marker'):
            continue
        db = re.search(r'dataBlock\s*=\s*"([^"]*)"', body)
        counts[(m.group(1), db.group(1) if db else '')] += 1
    return counts


def tree(path, markers):
    """Lines of the group tree: groups, then each object as '<Class> <name> : <dataBlock>', indented by depth."""
    stack, out = [], []  # stack: (class, index of its line in out or None)
    for line in path.read_text(errors='replace').splitlines():
        m = re.match(r'\s*instant (\w+) "([^"]*)"\s*\{', line)
        if m:
            shown = m.group(1) in GROUPS or m.group(1) != 'Marker' or markers
            stack.append((m.group(1), len(out) if shown else None))
            if shown:
                out.append('  ' * (len(stack) - 1) + f'{m.group(1)} {m.group(2)}')
            continue
        d = re.match(r'\s*dataBlock\s*=\s*"([^"]+)"', line)
        if d and stack and stack[-1][1] is not None and stack[-1][0] not in GROUPS:
            out[stack[-1][1]] += f' : {d.group(1)}'
        if re.match(r'\s*};\s*$', line) and stack:
            stack.pop()
    return out


GROUPS = ('SimGroup', 'SimSet', 'TeamGroup', 'SimPath', 'GroupTrigger')


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    parser.add_argument('command', choices=('summary', 'globals', 'objects', 'tree'))
    parser.add_argument('paths', nargs='+', help='.mis files or folders of them')
    parser.add_argument('--markers', action='store_true', help='tree: also list Marker objects')
    args = parser.parse_args()
    files = missions(args.paths)
    if args.command == 'summary':
        print('file\ttype\tdsctype\tscorelimit\tgravity\tdrag\theight\tted\tterraintype\thasterrain\tspawnbuy')
        for f in files:
            print('\t'.join(summary(f)))
    elif args.command == 'globals':
        print('file\tname\tvalue')
        for f in files:
            for k, v in GLOBAL.findall(f.read_text(errors='replace')):
                print(f'{f.name}\t{k}\t{v.strip()}')
    elif args.command == 'tree':
        for f in files:
            print(f'== {f.name}')
            print('\n'.join(tree(f, args.markers)))
    else:
        for f in files:
            counts = objects(f)
            print(f'== {f.name}: {sum(counts.values())} objects')
            for (cls, db), n in sorted(counts.items()):
                print(f'  {n:4} {cls} {db}'.rstrip())


if __name__ == '__main__':
    main()
