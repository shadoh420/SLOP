"""Measure an OBJ model: scale-exact orthographic render with a labelled metric grid, plus colour-feature positions.

Use it to read where details sit on a reference model (lights, labels, ports) instead of guessing from a texture.
The OBJ is imported with forward -Z / up Y, so the model frame is x right, y forward, z up; units are metres.
Needs Blender (4.2 or later; it brings NumPy).

  blender -b --python blender-ortho-ruler.py -- <model.obj> --out ruler_left.png [--view left|right|top|front]
                                               [--step 0.05] [--res 1600] [--find blue|yellow|orange ...]

Writes <out> (render + grid; red lines every --step metres, labelled) and prints, per --find colour, the
clusters found in the clean render as world-space ranges on the two in-view axes, e.g.
  FIND blue  y 0.069..0.079  z 0.151..0.178  px=332
"""
import argparse, math, os, sys

VIEWS = {  # camera offset direction from the centre, euler rotation, (horizontal axis, vertical axis) labels
    "left":  ((-1, 0, 0), (math.radians(90), 0, math.radians(-90)), ("y", "z")),
    "right": ((1, 0, 0), (math.radians(90), 0, math.radians(90)), ("y", "z")),
    "top":   ((0, 0, 1), (0, 0, math.radians(90)), ("y", "x")),
    "front": ((0, 1, 0), (math.radians(90), 0, math.radians(180)), ("x", "z")),
}
FIND = {  # simple RGB (0..1) masks on the clean render
    "blue":   lambda r, g, b: (b > 0.70) & (r < 0.47) & (b - r > 0.35),
    "yellow": lambda r, g, b: (r > 0.45) & (g > 0.28) & (b < 0.22) & (r - b > 0.30) & (g < r),
    "orange": lambda r, g, b: (r > 0.55) & (g > 0.25) & (g < 0.55) & (b < 0.25),
}

def main(argv):
    ap = argparse.ArgumentParser(prog="blender -b --python blender-ortho-ruler.py --", description=__doc__.split("\n")[0])
    ap.add_argument("obj", help="model as .obj (imported forward -Z / up Y)")
    ap.add_argument("--out", required=True, help="output PNG (grid overlay); <out>_clean.png is also written")
    ap.add_argument("--view", choices=sorted(VIEWS), default="left")
    ap.add_argument("--step", type=float, default=0.05, help="grid spacing in metres (default 0.05)")
    ap.add_argument("--res", type=int, default=1600, help="image width in pixels (default 1600)")
    ap.add_argument("--find", action="append", choices=sorted(FIND), default=[], help="report clusters of this colour")
    a = ap.parse_args(argv)
    if not os.path.isfile(a.obj) or not a.obj.lower().endswith(".obj"): raise SystemExit("not an .obj file: " + a.obj)
    if a.step <= 0: raise SystemExit("--step must be positive")

    import bpy, numpy as np
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # absolute path: with a relative one the importer misses the MTL's skin image (magenta render, --find finds nothing)
    bpy.ops.wm.obj_import(filepath=os.path.abspath(a.obj), forward_axis="NEGATIVE_Z", up_axis="Y")
    objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not objs: raise SystemExit("no mesh in " + a.obj)
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
    ctr, ext = (lo + hi) / 2, hi - lo

    sc = bpy.context.scene
    engines = {e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items}
    sc.render.engine = "BLENDER_EEVEE_NEXT" if "BLENDER_EEVEE_NEXT" in engines else "BLENDER_EEVEE"  # 4.2-4.x vs 5.x
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.65, 0.67, 0.70, 1)
    off, rot, (ha, va) = VIEWS[a.view]
    axis = {"x": 0, "y": 1, "z": 2}
    span_h, span_v = ext[axis[ha]] * 1.15 + 0.02, ext[axis[va]] * 1.15 + 0.02
    res_v = max(64, int(a.res * span_v / span_h))
    cam = bpy.data.objects.new("Ruler", bpy.data.cameras.new("Ruler")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.type = "ORTHO"; cam.data.ortho_scale = span_h; cam.data.clip_end = 20
    cam.data.sensor_fit = "HORIZONTAL"   # ortho_scale = horizontal span also when the frame is taller than wide (front view)
    cam.location = ctr + Vector(off) * 5; cam.rotation_euler = rot
    sc.render.resolution_x, sc.render.resolution_y = a.res, res_v
    bpy.context.view_layer.update()
    right, up = cam.matrix_world.col[0].xyz.normalized(), cam.matrix_world.col[1].xyz.normalized()
    s = span_h / a.res                                                   # metres per pixel

    base = os.path.splitext(os.path.abspath(a.out))[0]
    sc.render.filepath = base + "_clean.png"; bpy.ops.render.render(write_still=True)

    # colour clusters on the clean render, reported in world units on the view's two axes
    img = bpy.data.images.load(base + "_clean.png"); W, H = img.size
    px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)[::-1]   # row 0 = top
    for name in a.find:
        ys, xs = np.nonzero(FIND[name](px[..., 0], px[..., 1], px[..., 2]))
        if not len(xs): print("FIND", name, "none"); continue
        order = np.argsort(xs); xs, ys = xs[order], ys[order]; start = 0
        for i in range(1, len(xs) + 1):
            if i == len(xs) or xs[i] - xs[i - 1] > 4:
                gx, gy = xs[start:i], ys[start:i]; start = i
                if len(gx) < 15: continue
                corners = [ctr + right * ((x - W / 2) * s) + up * ((H / 2 - y) * s) for x, y in
                           ((gx.min(), gy.min()), (gx.max(), gy.max()))]
                hv = sorted(c[axis[ha]] for c in corners); vv = sorted(c[axis[va]] for c in corners)
                print(f"FIND {name}  {ha} {hv[0]:.3f}..{hv[1]:.3f}  {va} {vv[0]:.3f}..{vv[1]:.3f}  px={len(gx)}")

    # grid: thin emissive strips + labels placed between the camera and the model
    mat = bpy.data.materials.new("RulerRed"); mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear()
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (1, 0.05, 0.05, 1)
    nt.links.new(em.outputs[0], nt.nodes.new("ShaderNodeOutputMaterial").inputs[0])
    near = ctr + Vector(off) * 2.0
    def strip(p0, p1, wdt):
        me = bpy.data.meshes.new("l"); d = (p1 - p0).normalized(); n = d.cross(Vector(off)).normalized() * wdt
        me.from_pydata([p0 - n, p0 + n, p1 + n, p1 - n], [], [(0, 1, 2, 3)]); me.materials.append(mat)
        sc.collection.objects.link(bpy.data.objects.new("l", me))
    def label(text, p):
        cu = bpy.data.curves.new("t", "FONT"); cu.body = text; cu.size = min(span_h / 70, a.step * 0.28)
        o = bpy.data.objects.new("t", cu); o.data.materials.append(mat); o.location = p; o.rotation_euler = rot
        sc.collection.objects.link(o)
    half_h, half_v = span_h / 2, span_h * res_v / a.res / 2
    k0, k1 = math.floor((ctr[axis[ha]] - half_h) / a.step), math.ceil((ctr[axis[ha]] + half_h) / a.step)
    for k in range(k0, k1 + 1):                                          # lines at constant horizontal-axis value
        v = k * a.step; c = near.copy(); c[axis[ha]] = v
        strip(c - up * half_v, c + up * half_v, s * 0.6)
        label(f"{ha}{v:+.2f}", c + up * (half_v - span_h / 40) + right * (s * 4))
    k0, k1 = math.floor((ctr[axis[va]] - half_v) / a.step), math.ceil((ctr[axis[va]] + half_v) / a.step)
    for k in range(k0, k1 + 1):                                          # lines at constant vertical-axis value
        v = k * a.step; c = near.copy(); c[axis[va]] = v
        strip(c - right * half_h, c + right * half_h, s * 0.6)
        label(f"{va}{v:+.2f}", c - right * (half_h - s * 6) + up * (s * 4))
    sc.render.filepath = os.path.abspath(a.out); bpy.ops.render.render(write_still=True)
    print("RULER", a.view, f"{s * 1000:.3f} mm/px", "->", a.out)

if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["--help"])
