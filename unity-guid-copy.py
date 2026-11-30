"""Copy Unity assets plus every GUID-referenced dependency from one project into another, keeping .meta GUIDs.

Example (one art folder into another project; --dry reports first):
  python unity-guid-copy.py path/to/SourceProject path/to/TargetProject Assets/Art/Ships \
      --skip "Assets/SomePack/HDRP" --dry

Roots are paths relative to the source project. A root outside Assets/ (e.g. Audio) is copied to Assets/<root>.
Scripts, DLLs and archives are never copied, so old code cannot break the target's compile.
Dependencies are followed through text-serialized assets and .meta importer remaps (Force Text serialization).
Existing target files are left alone; ones whose GUID differs from the source are reported (--replace-mismatched).
Copy everything before Unity opens the target: models that find materials by name make stand-in materials otherwise.
"""
import argparse
import os
import re
import shutil
import sys

SKIP_EXT = {'.cs', '.dll', '.asmdef', '.asmref', '.js', '.boo', '.jslib', '.so', '.bundle', '.rsp', '.pdb', '.mdb', '.exe', '.zip', '.rar'}
TEXT_EXT = {'.mat', '.prefab', '.unity', '.asset', '.controller', '.overrideController', '.anim', '.mask', '.physicMaterial',
            '.mixer', '.terrainlayer', '.lighting', '.shadergraph', '.shadersubgraph', '.renderTexture', '.flare', '.cubemap'}
GUID = re.compile(r'guid: ([0-9a-f]{32})')


def target_rel(rel):
    return rel if rel.startswith('Assets/') else 'Assets/' + rel


def index_guids(src, bases):
    guid2rel = {}
    for base in bases:
        for d, _, fs in os.walk(os.path.join(src, base)):
            for f in fs:
                if f.endswith('.meta'):
                    p = os.path.join(d, f)
                    m = re.search(r'^guid: ([0-9a-f]{32})', open(p, errors='ignore').read(400), re.M)
                    if m:
                        guid2rel[m.group(1)] = os.path.relpath(p[:-5], src).replace('\\', '/')
    return guid2rel


def closure(src, roots, skip):
    bases = sorted({'Assets'} | {r.split('/')[0] for r in roots})
    guid2rel = index_guids(src, bases)
    todo, seen = [], set()
    for r in roots:
        full = os.path.join(src, r)
        if os.path.isfile(full):
            todo.append(r)
        elif os.path.isdir(full):
            for d, _, fs in os.walk(full):
                todo += [os.path.relpath(os.path.join(d, f), src).replace('\\', '/') for f in fs if not f.endswith('.meta')]
        else:
            sys.exit(f'error: root not found in source: {r}')
    while todo:
        rel = todo.pop()
        if rel in seen or os.path.splitext(rel)[1].lower() in SKIP_EXT or any(rel == s or rel.startswith(s + '/') for s in skip):
            continue
        seen.add(rel)
        # .meta files carry importer remaps (e.g. a model's external materials), so follow their GUIDs too.
        sources = [rel + '.meta'] + ([rel] if os.path.splitext(rel)[1] in TEXT_EXT else [])
        for s in sources:
            p = os.path.join(src, s)
            if not os.path.isfile(p):
                continue
            for g in set(GUID.findall(open(p, errors='ignore').read())):
                dep = guid2rel.get(g)
                if dep and dep != rel and os.path.isfile(os.path.join(src, dep)):
                    todo.append(dep)
    return seen


def meta_guid(path):
    if not os.path.isfile(path):
        return None
    m = re.search(r'^guid: ([0-9a-f]{32})', open(path, errors='ignore').read(400), re.M)
    return m and m.group(1)


def mismatched(src, dst, files):
    """Target files whose GUID differs from the source. Unity creates these when it imports a model whose
    by-name materials were not copied yet; references to the source GUID then stay broken."""
    return sorted(r for r in files if os.path.exists(os.path.join(dst, target_rel(r)))
                  and meta_guid(os.path.join(dst, target_rel(r)) + '.meta') not in (None, meta_guid(os.path.join(src, r) + '.meta')))


def copy(src, dst, files, replace=()):
    copied = 0
    for rel in sorted(files):
        out = os.path.join(dst, target_rel(rel))
        if os.path.exists(out) and rel not in replace:
            continue
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copy2(os.path.join(src, rel), out)
        if os.path.exists(os.path.join(src, rel + '.meta')):
            shutil.copy2(os.path.join(src, rel + '.meta'), out + '.meta')
        d = os.path.dirname(rel)  # parent folder metas keep folder GUIDs stable
        while d and d != 'Assets':
            dm, om = os.path.join(src, d + '.meta'), os.path.join(dst, target_rel(d) + '.meta')
            if os.path.exists(dm) and not os.path.exists(om):
                shutil.copy2(dm, om)
            d = os.path.dirname(d)
        copied += 1
    return copied


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('source_project')
    ap.add_argument('target_project')
    ap.add_argument('roots', nargs='+', help='files or folders relative to the source project')
    ap.add_argument('--skip', action='append', default=[], help='relative path prefix never copied (repeatable)')
    ap.add_argument('--dry', action='store_true', help='report size and largest folders without copying')
    ap.add_argument('--replace-mismatched', action='store_true',
                    help='overwrite target files whose GUID differs from the source (Unity-generated stand-ins)')
    a = ap.parse_args()
    if not os.path.isdir(os.path.join(a.source_project, 'Assets')):
        ap.error(f'source has no Assets folder: {a.source_project}')
    if not os.path.isdir(os.path.join(a.target_project, 'ProjectSettings')):
        ap.error(f'target has no ProjectSettings folder: {a.target_project}')
    roots = [r.replace('\\', '/').strip('/') for r in a.roots]
    skip = [s.replace('\\', '/').strip('/') for s in a.skip]

    files = closure(a.source_project, roots, skip)
    size = sum(os.path.getsize(os.path.join(a.source_project, r)) for r in files)
    bad = mismatched(a.source_project, a.target_project, files)
    if bad:
        print(f'{len(bad)} target files have a different GUID than the source'
              f'{" (replacing)" if a.replace_mismatched and not a.dry else "; rerun with --replace-mismatched"}:')
        for r in bad[:20]:
            print('  ' + r)
    if a.dry:
        by = {}
        for r in files:
            k = '/'.join(r.split('/')[:3])
            by[k] = by.get(k, 0) + os.path.getsize(os.path.join(a.source_project, r))
        for k, v in sorted(by.items(), key=lambda kv: -kv[1])[:20]:
            print(f'{v / 2**30:6.2f} GB  {k}')
        print(f'{len(files)} files, {size / 2**30:.2f} GB (dry run)')
        return
    copied = copy(a.source_project, a.target_project, files, set(bad) if a.replace_mismatched else ())
    print(f'{len(files)} files, {size / 2**30:.2f} GB, copied {copied}')


if __name__ == '__main__':
    main()
