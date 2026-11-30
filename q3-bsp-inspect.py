"""Answer common questions about a Quake 3 BSP (IBSP v46) inside a pk3, or a loose .bsp file.

  ents    entity class counts, then every non-light entity on one line (--class to pick one class)
  stats   counts: shaders, brushes, sides, patches (solid), models, leafs, entities
  at      brushes containing a point (grown by a player box with --half W H), with shader and contents
          names and the brush model that owns them, plus patch surfaces whose bounds hold the point
  brush   planes, side shaders and axial bounds of the given brush numbers
  missing shaders/textures and entity sounds/models the map names that no pk3 given holds
          (--paks: the other pk3s or a folder of them, e.g. baseq3)
  shader-images  images inside the map's shader stages (map, clampMap, animMap, skyParms) that no pk3 holds
  targets entities whose target names no targetname
  check   lump sizes and alignment, lightmap rectangles (128x128 pages), mesh indexes

Usage:
  python q3-bsp-inspect.py ents    MAP.pk3 [--map NAME] [--class info_player_deathmatch]
  python q3-bsp-inspect.py stats   MAP.pk3 [--map NAME]
  python q3-bsp-inspect.py at      MAP.pk3 X Y Z [--half 15 24] [--map NAME]
  python q3-bsp-inspect.py brush   MAP.pk3 N [N ...] [--map NAME]
  python q3-bsp-inspect.py missing MAP.pk3 [--map NAME] --paks path/to/baseq3 [more.pk3 ...]

--map picks the BSP when the pk3 holds several (name or maps/name.bsp). Units are Q3 units.
"""
import argparse
import re
import struct
import sys
import zipfile
from collections import Counter
from pathlib import Path

CONTENTS = {0x1: 'SOLID', 0x8: 'LAVA', 0x10: 'SLIME', 0x20: 'WATER', 0x40: 'FOG', 0x8000: 'AREAPORTAL', 0x10000: 'PLAYERCLIP',
            0x20000: 'MONSTERCLIP', 0x40000: 'TELEPORTER', 0x80000: 'JUMPPAD', 0x100000: 'CLUSTERPORTAL',
            0x200000: 'DONOTENTER', 0x400000: 'BOTCLIP', 0x800000: 'MOVER', 0x1000000: 'ORIGIN', 0x2000000: 'BODY',
            0x4000000: 'CORPSE', 0x8000000: 'DETAIL', 0x10000000: 'STRUCTURAL', 0x20000000: 'TRANSLUCENT',
            0x40000000: 'TRIGGER', 0x80000000: 'NODROP'}


def contents_names(bits):
    return '|'.join(n for b, n in CONTENTS.items() if bits & b) or '0'


class Bsp:
    def __init__(self, name, data):
        if len(data) < 8 + 17 * 8 or data[:4] != b'IBSP' or struct.unpack_from('<i', data, 4)[0] != 46:
            raise ValueError(f'{name} is not a Quake 3 IBSP v46 file')
        self.name, self.data = name, data
        self.lumps = [struct.unpack_from('<ii', data, 8 + 8 * i) for i in range(17)]
        bad = [i for i, (offset, length) in enumerate(self.lumps) if offset < 0 or length < 0 or offset + length > len(data)]
        if bad:
            raise ValueError(f'{name} is truncated or corrupt: lumps {bad} point past the end of the file')
        self.shaders = [(s[:64].split(b'\0')[0].decode('latin-1'),) + struct.unpack('<ii', s[64:72]) for s in self.records(1, 72)]
        self.planes = [struct.unpack('<4f', p) for p in self.records(2, 16)]
        self.models = [struct.unpack('<6f4i', m) for m in self.records(7, 40)]
        self.brushes = [struct.unpack('<3i', b) for b in self.records(8, 12)]
        self.sides = [struct.unpack('<2i', s) for s in self.records(9, 8)]
        self.owner = {b: i for i, m in enumerate(self.models) for b in range(m[8], m[8] + m[9])}

    def records(self, lump, size):
        offset, length = self.lumps[lump]
        return [self.data[offset + k * size:offset + (k + 1) * size] for k in range(length // size)]

    def entities(self):
        offset, length = self.lumps[0]
        text = self.data[offset:offset + length].decode('latin-1')
        return [dict(re.findall(r'"([^"]*)"\s+"([^"]*)"', block)) for block in re.findall(r'\{([^{}]*)\}', text)]

    def patches(self):
        verts = self.records(10, 44)
        for index, s in enumerate(self.records(13, 104)):
            shader, _fog, kind, first, count = struct.unpack_from('<5i', s)
            if kind == 2:
                points = [struct.unpack_from('<3f', v) for v in verts[first:first + count]]
                yield index, shader, [min(p[a] for p in points) for a in range(3)], [max(p[a] for p in points) for a in range(3)]

    def bounds(self, brush):
        first, count, _ = self.brushes[brush]
        lo, hi = [-1e9] * 3, [1e9] * 3
        for plane, _ in self.sides[first:first + count]:
            n, d = self.planes[plane][:3], self.planes[plane][3]
            for a in range(3):
                if sum(abs(n[b]) for b in range(3) if b != a) < 1e-6:
                    if abs(n[a] - 1) < 1e-6:
                        hi[a] = min(hi[a], d)
                    elif abs(n[a] + 1) < 1e-6:
                        lo[a] = max(lo[a], -d)
        return lo, hi


def open_bsp(source, map_name):
    path = Path(source)
    if not path.is_file():
        sys.exit(f'error: no such file: {source}')
    if path.suffix.lower() == '.bsp':
        return Bsp(path.name, path.read_bytes())
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        sys.exit(f'error: not a pk3/zip or .bsp: {source}')
    bsps = [n for n in archive.namelist() if n.lower().endswith('.bsp')]
    if map_name:
        want = map_name.lower().replace('\\', '/')
        want = want if want.endswith('.bsp') else f'maps/{want}.bsp'
        bsps = [n for n in bsps if n.lower() == want or n.lower().endswith('/' + want.rsplit('/', 1)[-1])]
    if len(bsps) != 1:
        sys.exit(f'error: {len(bsps)} matching BSPs in {source}; pick one with --map: {", ".join(bsps[:12])}')
    return Bsp(bsps[0], archive.read(bsps[0]))


def cmd_ents(bsp, args):
    ents = bsp.entities()
    print(', '.join(f'{c} x{n}' for c, n in sorted(Counter(e.get('classname', '?') for e in ents).items())))
    for index, e in enumerate(ents):
        cls = e.get('classname', '?')
        if (args.cls and cls != args.cls) or (not args.cls and cls == 'light'):
            continue
        print(index, cls, ' '.join(f'{k}={v}' for k, v in sorted(e.items()) if k != 'classname'))


def cmd_stats(bsp, args):
    patches = list(bsp.patches())
    solid = sum(1 for _, s, _, _ in patches if bsp.shaders[s][2] & 1)
    print(f'{bsp.name}: shaders {len(bsp.shaders)}, brushes {len(bsp.brushes)}, sides {len(bsp.sides)}, '
          f'patches {len(patches)} ({solid} solid), models {len(bsp.models)}, leafs {bsp.lumps[4][1] // 48}, '
          f'entities {len(bsp.entities())}')


def cmd_at(bsp, args):
    p, (hw, hh) = args.point, args.half
    hits = 0
    for index, (first, count, shader) in enumerate(bsp.brushes):
        if all(n[0] * p[0] + n[1] * p[1] + n[2] * p[2] - n[3] - (hw * (abs(n[0]) + abs(n[1])) + hh * abs(n[2])) <= 0
               for n in (bsp.planes[s[0]] for s in bsp.sides[first:first + count])):
            name, flags, contents = bsp.shaders[shader]
            lo, hi = bsp.bounds(index)
            print(f'brush {index} model {bsp.owner.get(index)} {name} contents={contents_names(contents)} surf=0x{flags:x} '
                  f'bounds {fmt(lo)} {fmt(hi)}')
            hits += 1
    for index, shader, lo, hi in bsp.patches():
        if all(lo[a] - (hh if a == 2 else hw) <= p[a] <= hi[a] + (hh if a == 2 else hw) for a in range(3)):
            print(f'patch surface {index} {bsp.shaders[shader][0]} contents={contents_names(bsp.shaders[shader][2])} bounds {fmt(lo)} {fmt(hi)}')
            hits += 1
    if not hits:
        print('nothing at this point')


def cmd_brush(bsp, args):
    for index in args.numbers:
        if not 0 <= index < len(bsp.brushes):
            sys.exit(f'error: brush {index} out of range (0..{len(bsp.brushes) - 1})')
        first, count, shader = bsp.brushes[index]
        name, flags, contents = bsp.shaders[shader]
        lo, hi = bsp.bounds(index)
        print(f'brush {index} model {bsp.owner.get(index)} {name} contents={contents_names(contents)} sides {count} bounds {fmt(lo)} {fmt(hi)}')
        for plane, side_shader in bsp.sides[first:first + count]:
            n = bsp.planes[plane]
            side = bsp.shaders[side_shader][0] if side_shader >= 0 else '-'
            print(f'    normal ({n[0]:.4f} {n[1]:.4f} {n[2]:.4f}) dist {n[3]:.3f}  {side}')


def load_paks(source, items):
    """Files and shader scripts of the map's own pk3 plus the given pk3s/folders.
    Returns (lowercase file names, {shader name: (script, body)}); the first definition wins."""
    paks = []
    for item in items:
        p = Path(item)
        paks += sorted(p.glob('*.pk3')) if p.is_dir() else [p]
    missing_paths = [str(p) for p in paks if not p.is_file()]
    if missing_paths:
        sys.exit(f'error: no such pk3: {", ".join(missing_paths)}')
    files, bodies = set(), {}
    for pak in [Path(source)] + paks if Path(source).suffix.lower() != '.bsp' else paks:
        try:
            z = zipfile.ZipFile(pak)
        except zipfile.BadZipFile:
            sys.exit(f'error: not a readable pk3: {pak}')
        with z:
            for n in z.namelist():
                files.add(n.lower())
                if n.lower().startswith('scripts/') and n.lower().endswith('.shader'):
                    text = re.sub(r'//[^\n]*', '', z.read(n).decode('latin-1'))
                    for m in re.finditer(r'([^\s{}]+)\s*\{((?:[^{}]|\{[^{}]*\})*)\}', text):
                        bodies.setdefault(m.group(1).lower(), (n, m.group(2)))
    return files, bodies


def has_image(files, name):
    base = re.sub(r'\.(tga|jpg)$', '', name.lower().replace('\\', '/'))
    return any(base + e in files for e in ('.tga', '.jpg'))


def cmd_missing(bsp, args, source):
    files, bodies = load_paks(source, args.paks)
    shader_names = set(bodies)

    def found(name):
        base = re.sub(r'\.(tga|jpg)$', '', name.lower())
        return base in shader_names or any(base + e in files for e in ('.tga', '.jpg'))
    shaders = sorted({s[0].lower() for s in bsp.shaders} - {'noshader'})
    lost = [s for s in shaders if not found(s) and not s.startswith('textures/common/') and not s.startswith('*')]
    refs = set()
    for e in bsp.entities():
        for k, v in e.items():
            v = v.lower().replace('\\', '/')
            if k == 'music':  # "intro loop": up to two tracks
                refs.update(v.split())
            elif k == 'noise' and v and not v.startswith('*'):
                refs.add(v if '.' in v.rsplit('/', 1)[-1] else v + '.wav')  # the game adds .wav to a bare speaker name
            elif k in ('model', 'model2') and v and not v.startswith('*'):
                refs.add(v)
    refs = sorted(refs)
    lost_files = [r for r in refs if r not in files]
    print(f'{bsp.name}: {len(shaders)} shaders, {len(lost)} not found; {len(refs)} entity files, {len(lost_files)} not found')
    for s in lost:
        print('  shader', s)
    for r in lost_files:
        print('  file  ', r)


def cmd_shader_images(bsp, args, source):
    """Images named inside the map's shader stages (map, clampMap, animMap, skyParms) that no pk3 holds."""
    files, bodies = load_paks(source, args.paks)
    lost = 0
    for name in sorted({s[0].lower() for s in bsp.shaders}):
        if name not in bodies:
            continue
        script, body = bodies[name]
        images = re.findall(r'(?im)^\s*(?:map|clampmap)\s+(\S+)', body)
        for line in re.findall(r'(?im)^\s*animmap\s+\S+\s+(.*)$', body):
            images += line.split()
        for sky in re.findall(r'(?im)^\s*skyparms\s+(\S+)', body):
            if sky != '-':
                images += [f'{sky}_{side}' for side in ('rt', 'bk', 'lf', 'ft', 'up', 'dn')]
        bad = [i for i in images if not i.startswith('$') and not has_image(files, i)]
        if bad:
            lost += len(bad)
            print(f'{name} ({script}): {" ".join(bad)}')
    print(f'{lost} stage image(s) not found')


def cmd_targets(bsp, args):
    """Entities whose target names no entity's targetname."""
    ents = bsp.entities()
    names = {e['targetname'] for e in ents if 'targetname' in e}
    dangling = [(i, e) for i, e in enumerate(ents) if 'target' in e and e['target'] not in names]
    for i, e in dangling:
        where = ' '.join(f'{k}={e[k]}' for k in ('origin', 'model') if k in e)
        print(f'{i} {e.get("classname", "?")} target={e["target"]} {where}'.rstrip())
    print(f'{len(dangling)} dangling target(s)')


SIZES = (('entities', 1), ('shaders', 72), ('planes', 16), ('nodes', 36), ('leafs', 48), ('leafsurfaces', 4),
         ('leafbrushes', 4), ('models', 40), ('brushes', 12), ('brushsides', 8), ('drawverts', 44), ('drawindexes', 4),
         ('fogs', 72), ('surfaces', 104), ('lightmaps', 128 * 128 * 3), ('lightgrid', 8), ('visibility', 1))


def cmd_check(bsp, args):
    """Structural checks: lump sizes and alignment, surface lightmap rectangles (128x128 pages), mesh indexes."""
    problems = 0
    for i, ((name, size), (offset, length)) in enumerate(zip(SIZES, bsp.lumps)):
        notes = [n for n, bad in (('length not a multiple of %d' % size, length % size),
                                  ('offset not 4-byte aligned', length and offset % 4)) if bad]
        problems += len(notes)
        print(f'{i:2} {name:12} offset {offset:9} length {length:9} count {length // size:7}' + (' ! ' + '; '.join(notes) if notes else ''))
    pages = bsp.lumps[14][1] // (128 * 128 * 3)
    indexes = bsp.records(11, 4)
    bad_rects, bad_meshes = Counter(), Counter()
    for s in bsp.records(13, 104):
        _shader, _fog, kind, _v0, verts, first, count, lm, lx, ly, lw, lh = struct.unpack_from('<12i', s)
        if lm >= 0 and (lm >= pages or min(lx, ly, lw, lh) < 0 or lx + lw > 128 or ly + lh > 128):
            bad_rects[kind] += 1
        if count and any(not 0 <= struct.unpack('<i', r)[0] < verts for r in indexes[first:first + count]):
            bad_meshes[kind] += 1
    problems += sum(bad_rects.values()) + sum(bad_meshes.values())
    print(f'lightmap pages {pages}; surfaces with a bad lightmap rect by type {dict(bad_rects) or "none"}; '
          f'with mesh indexes outside their vertices by type {dict(bad_meshes) or "none"}')
    print(f'{problems} problem(s)')


def fmt(v):
    return '(' + ' '.join('-' if abs(x) >= 1e9 else f'{x + 0:g}' for x in v) + ')'


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                     epilog='\n'.join(__doc__.splitlines()[2:]))
    sub = parser.add_subparsers(dest='command', required=True)
    commands = {}
    for name in ('ents', 'stats', 'at', 'brush', 'missing', 'shader-images', 'targets', 'check'):
        commands[name] = sub.add_parser(name)
        commands[name].add_argument('source', help='map pk3 or a loose .bsp')
        commands[name].add_argument('--map', help='which BSP in the pk3 (name or maps/name.bsp)')
    commands['ents'].add_argument('--class', dest='cls', help='only entities of this classname (lights included)')
    commands['at'].add_argument('point', type=float, nargs=3, metavar=('X', 'Y', 'Z'))
    commands['at'].add_argument('--half', type=float, nargs=2, default=(0.0, 0.0), metavar=('W', 'H'),
                                help='grow by a box: half width (x/y) and half height (z); a Q3 player is 15 24')
    commands['brush'].add_argument('numbers', type=int, nargs='+')
    for name in ('missing', 'shader-images'):
        commands[name].add_argument('--paks', nargs='+', required=True, help='other pk3s, or folders of pk3s')
    args = parser.parse_args()
    try:
        bsp = open_bsp(args.source, args.map)
    except ValueError as error:
        sys.exit(f'error: {error}')
    handler = globals()['cmd_' + args.command.replace('-', '_')]
    if args.command in ('missing', 'shader-images'):
        handler(bsp, args, args.source)
    else:
        handler(bsp, args)


if __name__ == '__main__':
    main()
