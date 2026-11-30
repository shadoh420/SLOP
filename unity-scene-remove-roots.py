"""Remove named top-level objects (plain GameObjects or prefab instances) from a Unity text scene, with everything under
them (child objects, components, nested prefab instances and their stripped objects), leaving every other byte as it
was. Refuses if a name is missing or ambiguous, or if anything left still references a removed object.
Needs Force Text serialization. Close the scene in Unity first, and keep a copy (or commit) before running.

usage: unity-scene-remove-roots.py SCENE.unity NAME [NAME ...] [--dry-run]"""
import re, sys

argv = [a for a in sys.argv[1:] if a != "--dry-run"]
dry_run = len(argv) != len(sys.argv) - 1
if len(argv) < 2 or argv[0] in ("-h", "--help"):
    sys.exit(__doc__)
path, names = argv[0], argv[1:]
try:
    text = open(path, encoding="utf-8", newline="").read()
except (OSError, UnicodeDecodeError) as error:
    sys.exit(f"error: cannot read {path} as a text scene ({error})")
if "--- !u!" not in text:
    sys.exit(f"error: no YAML objects in {path}; is the project on Force Text serialization?")
heads = list(re.finditer(r"^--- !u!(\d+) &(-?\d+)([^\n]*)\n", text, re.M))
docs = []  # (type, id, stripped, start, end)
for i, m in enumerate(heads):
    docs.append((m.group(1), m.group(2), "stripped" in m.group(3), m.start(), heads[i + 1].start() if i + 1 < len(heads) else len(text)))
body = {d[1]: text[d[3]:d[4]] for d in docs}
kind = {d[1]: d[0] for d in docs}


def ref(b, field):
    m = re.search(r"^\s*" + field + r": \{fileID: (-?\d+)", b, re.M)
    return m.group(1) if m else None


go_of = {i: ref(b, "m_GameObject") for i, b in body.items() if kind[i] not in ("1", "1001")}
transforms = {i for i in body if kind[i] in ("4", "224")}
father = {i: ref(body[i], "m_Father") for i in transforms}
instance_of = {i: ref(b, "m_PrefabInstance") for i, b in body.items() if kind[i] != "1001"}
parent_of_instance = {i: ref(body[i], "m_TransformParent") for i in body if kind[i] == "1001"}
name_of = {i: re.search(r"m_Name: (.*)", body[i]).group(1).strip() for i in body if kind[i] == "1" and "m_Name:" in body[i]}
instance_name = {i: (re.search(r"propertyPath: m_Name\s+value: (.*)", body[i]) or [None, None])[1] for i in parent_of_instance}

roots = {}
for i, n in name_of.items():  # plain root GameObjects: their transform has no father
    t = next((c for c, g in go_of.items() if g == i and c in transforms), None)
    if n in names and t and father.get(t) == "0" and instance_of.get(i) in ("0", None):
        roots.setdefault(n, []).append(("go", i))
for i, n in instance_name.items():
    if n and n.strip() in names and parent_of_instance[i] == "0":
        roots.setdefault(n.strip(), []).append(("instance", i))
bad = [n for n in names if len(roots.get(n, [])) != 1]
if bad:
    sys.exit(f"missing or ambiguous: {', '.join(f'{n} ({len(roots.get(n, []))})' for n in bad)}")

doomed = set()


def drop_go(g):
    doomed.add(g)
    for c, owner in go_of.items():
        if owner == g:
            doomed.add(c)
            if c in transforms:
                drop_transform(c)


def drop_transform(t):
    for c, f in father.items():
        if f == t:
            drop_go(go_of[c])
    for p, parent in parent_of_instance.items():
        if parent == t:
            drop_instance(p)


def drop_instance(p):
    doomed.add(p)
    for i, inst in instance_of.items():
        if inst == p:  # its stripped objects, and objects added under them
            doomed.add(i)
            if kind[i] == "1":
                drop_go(i)
            elif i in transforms:
                drop_transform(i)


for n in names:
    what, i = roots[n][0]
    drop_go(i) if what == "go" else drop_instance(i)

kept = [d for d in docs if d[1] not in doomed]
out = text[:docs[0][3]] + "".join(text[d[3]:d[4]] for d in kept)
# The scene's root list (SceneRoots) names removed roots: drop those entries.
out = re.sub(r"^  - \{fileID: (-?\d+)\}\n", lambda m: "" if m.group(1) in doomed else m.group(0), out, flags=re.M)
dangling = {m.group(1) for m in re.finditer(r"fileID: (-?\d+)\}", out)} & doomed
if dangling:
    sys.exit(f"still referenced after removal: {sorted(dangling)[:10]}")
if not dry_run:
    open(path, "w", encoding="utf-8", newline="").write(out)
print(f"{'would remove' if dry_run else 'removed'} {len(names)} roots, {len(doomed)} objects; {len(text)} -> {len(out)} bytes")
