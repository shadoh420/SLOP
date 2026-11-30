"""unity-guid-copy.py on two synthetic projects. usage: python tests/test_unity_guid_copy.py"""
import importlib.util
import os
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('unity_guid_copy', os.path.join(os.path.dirname(__file__), '..', 'unity-guid-copy.py'))
cgc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cgc)


def write(root, rel, text=''):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as f:
        f.write(text)


class CopyGuidClosureTest(unittest.TestCase):
    def test_follows_guid_dependencies_and_skips_scripts(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as dst:
            tex, snd = 'a' * 32, 'b' * 32
            write(src, 'Assets/Pack/m.mat', f'm_Texture: {{fileID: 2800000, guid: {tex}, type: 3}}')
            write(src, 'Assets/Pack/m.mat.meta', 'guid: ' + 'c' * 32)
            write(src, 'Assets/Pack/Code.cs')
            write(src, 'Assets/Other/t.png')
            write(src, 'Assets/Other/t.png.meta', 'guid: ' + tex)
            write(src, 'Assets/Other.meta', 'guid: ' + 'd' * 32)
            write(src, 'Assets/Unused/u.png')
            write(src, 'Audio/v.wav')
            write(src, 'Audio/v.wav.meta', 'guid: ' + snd)
            os.makedirs(os.path.join(dst, 'ProjectSettings'))

            files = cgc.closure(src, ['Assets/Pack', 'Audio'], skip=[])
            self.assertEqual(files, {'Assets/Pack/m.mat', 'Assets/Other/t.png', 'Audio/v.wav'})
            self.assertEqual(cgc.copy(src, dst, files), 3)
            for rel in ['Assets/Other/t.png.meta', 'Assets/Other.meta', 'Assets/Audio/v.wav.meta']:
                self.assertTrue(os.path.exists(os.path.join(dst, rel)), rel)
            self.assertEqual(cgc.copy(src, dst, files), 0)  # existing files are left alone

            self.assertEqual(cgc.closure(src, ['Assets/Pack'], skip=['Assets/Other']), {'Assets/Pack/m.mat'})

    def test_follows_model_meta_remaps_and_replaces_generated_stand_ins(self):
        with tempfile.TemporaryDirectory() as src, tempfile.TemporaryDirectory() as dst:
            mat = 'e' * 32
            write(src, 'Assets/Models/a.fbx')
            write(src, 'Assets/Models/a.fbx.meta', f'guid: {"f" * 32}\nexternalObjects:\n  second: {{fileID: 2100000, guid: {mat}, type: 2}}')
            write(src, 'Assets/Models/Materials/a.mat')
            write(src, 'Assets/Models/Materials/a.mat.meta', 'guid: ' + mat)
            os.makedirs(os.path.join(dst, 'ProjectSettings'))
            write(dst, 'Assets/Models/Materials/a.mat', 'unity stand-in')
            write(dst, 'Assets/Models/Materials/a.mat.meta', 'guid: ' + '1' * 32)

            files = cgc.closure(src, ['Assets/Models/a.fbx'], skip=[])
            self.assertIn('Assets/Models/Materials/a.mat', files)
            bad = cgc.mismatched(src, dst, files)
            self.assertEqual(bad, ['Assets/Models/Materials/a.mat'])
            cgc.copy(src, dst, files, set(bad))
            self.assertEqual(cgc.meta_guid(os.path.join(dst, 'Assets/Models/Materials/a.mat.meta')), mat)


if __name__ == '__main__':
    unittest.main()
