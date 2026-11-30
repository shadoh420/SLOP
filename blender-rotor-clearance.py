"""Swept clearance of a rotating part (rotor, fan, barrel cluster) against a static body over one turn, in Blender.
The part spins about its own local axis through its origin. Per angle: a BVH intersection test plus the closest
approach (part vertices to the body surface and body vertices to the part surface). Modifiers are applied; the blend
is only read. Clearance is sampled at each --step, so a contact narrower than one step can be missed.
Prints CLEAR lines (distances in mm, for a scene in metres) and exits 1 if any angle intersects.
Example (a 4-fold rotor repeats every 90 deg):
  blender -b --python-exit-code 1 --python blender-rotor-clearance.py -- --blend machine.blend --body Housing --part Rotor --period 90
"""
import argparse, math, os, sys
import bpy, bmesh
from mathutils import Matrix
from mathutils.bvhtree import BVHTree


def main(argv):
    ap = argparse.ArgumentParser(prog="blender -b --python blender-rotor-clearance.py --", description=__doc__.split("\n")[0])
    ap.add_argument("--blend", required=True, help=".blend file holding both objects")
    ap.add_argument("--body", required=True, help="static mesh object")
    ap.add_argument("--part", required=True, help="rotating mesh object")
    ap.add_argument("--axis", choices=["x", "y", "z"], default="y", help="the part's local spin axis (default y)")
    ap.add_argument("--period", type=float, default=360.0,
                    help="degrees after which the part repeats (default 360; 90 for a 4-fold cluster)")
    ap.add_argument("--step", type=float, default=1.5, help="angle step in degrees (default 1.5)")
    a = ap.parse_args(argv)
    blend = os.path.abspath(a.blend)
    if not os.path.isfile(blend): raise SystemExit("blend file not found: " + blend)
    if a.step <= 0 or a.period <= 0: raise SystemExit("--step and --period must be positive")
    if a.body == a.part: raise SystemExit("--body and --part must be different objects")
    bpy.ops.wm.open_mainfile(filepath=blend)
    for name in (a.body, a.part):
        o = bpy.data.objects.get(name)
        if o is None or o.type != "MESH":
            meshes = sorted(o.name for o in bpy.data.objects if o.type == "MESH")
            raise SystemExit(f"no mesh object '{name}' in {blend}; mesh objects: {', '.join(meshes)}")
    dg = bpy.context.evaluated_depsgraph_get()
    body_obj, part_obj = bpy.data.objects[a.body], bpy.data.objects[a.part]
    body = bmesh.new(); body.from_object(body_obj, dg); body.transform(body_obj.matrix_world)
    part = bmesh.new(); part.from_object(part_obj, dg)
    if not body.verts or not part.verts: raise SystemExit("empty mesh: " + (a.body if not body.verts else a.part))
    body_tree = BVHTree.FromBMesh(body)
    rest = part_obj.matrix_world.copy()
    n = max(1, int(round(a.period / a.step)))
    worst, hits_total = (1e9, None, None), 0
    for i in range(n + 1):
        ang = i * a.period / n
        bar = part.copy(); bar.transform(rest @ Matrix.Rotation(math.radians(ang), 4, a.axis.upper()))
        bar_tree = BVHTree.FromBMesh(bar)
        hits = body_tree.overlap(bar_tree)
        best = (1e9, None)
        for v in bar.verts:
            d = body_tree.find_nearest(v.co)[3]
            if d is not None and d < best[0]: best = (d, v.co.copy())
        for v in body.verts:
            d = bar_tree.find_nearest(v.co)[3]
            if d is not None and d < best[0]: best = (d, v.co.copy())
        hits_total += len(hits)
        if best[0] < worst[0]: worst = (best[0], ang, best[1])
        if i % 5 == 0 or hits:
            print(f"CLEAR angle={ang:5.1f} min={best[0] * 1000:.2f} mm at ({best[1].x:.4f}, {best[1].y:.4f}, "
                  f"{best[1].z:.4f}) intersections={len(hits)}")
        bar.free()
    print(f"CLEAR MIN {worst[0] * 1000:.2f} mm at angle {worst[1]:.1f} near ({worst[2].x:.4f}, {worst[2].y:.4f}, "
          f"{worst[2].z:.4f}); intersecting face pairs over {a.period:g} deg: {hits_total}")
    if hits_total: sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["--help"])
