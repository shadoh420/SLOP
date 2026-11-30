"""blender-rotor-clearance.py and blender-ortho-ruler.py on synthetic scenes. Skipped without Blender.
Blender is found on PATH or through the BLENDER environment variable (path to blender.exe).
usage: python tests/test_blender_tools.py"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLENDER = os.environ.get('BLENDER') or shutil.which('blender')
SCENE = r'''
import bpy, sys
out, bar_length = sys.argv[sys.argv.index("--") + 1], float(sys.argv[-1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1, location=(2, 0, 0)); bpy.context.object.name = "Housing"
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0)); bar = bpy.context.object; bar.name = "Rotor"
bar.scale = (bar_length, 0.1, 0.1); bpy.ops.object.transform_apply(scale=True)
bpy.ops.wm.save_as_mainfile(filepath=out + ".blend")
bpy.ops.wm.obj_export(filepath=out + ".obj", forward_axis="NEGATIVE_Z", up_axis="Y")
'''


def blender(*args):
    return subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', *args], capture_output=True, text=True)


@unittest.skipUnless(BLENDER, 'Blender not found (set BLENDER or put blender on PATH)')
class BlenderTools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / 'scene.py').write_text(SCENE)

    def tearDown(self):
        self.tmp.cleanup()

    def scene(self, name, bar_length):
        out = blender('--python', str(self.dir / 'scene.py'), '--', str(self.dir / name), str(bar_length))
        self.assertEqual(out.returncode, 0, out.stderr[-2000:])
        return self.dir / name

    def test_clearance(self):
        clear = self.scene('clear', 1.2)    # bar tip 0.6 from the axis, housing face at 1.5: 0.9 m clear
        out = blender('--python', str(ROOT / 'blender-rotor-clearance.py'), '--', '--blend', f'{clear}.blend',
                      '--body', 'Housing', '--part', 'Rotor', '--axis', 'z', '--period', '180', '--step', '15')
        self.assertEqual(out.returncode, 0, out.stdout[-2000:] + out.stderr[-2000:])
        self.assertIn('CLEAR MIN 900.00 mm', out.stdout)
        hits = self.scene('hits', 3.4)      # bar tip 1.7: passes through the housing
        out = blender('--python', str(ROOT / 'blender-rotor-clearance.py'), '--', '--blend', f'{hits}.blend',
                      '--body', 'Housing', '--part', 'Rotor', '--axis', 'z', '--period', '180', '--step', '15')
        self.assertEqual(out.returncode, 1, out.stdout[-2000:])

    def test_ortho_ruler(self):
        model = self.scene('model', 1.2)
        png = self.dir / 'ruler.png'
        out = blender('--python', str(ROOT / 'blender-ortho-ruler.py'), '--', f'{model}.obj', '--out', str(png),
                      '--view', 'top', '--res', '400')
        self.assertEqual(out.returncode, 0, out.stdout[-2000:] + out.stderr[-2000:])
        self.assertIn('RULER top', out.stdout)
        self.assertTrue(png.is_file() and (self.dir / 'ruler_clean.png').is_file())


if __name__ == '__main__':
    unittest.main()
