"""presentmon-summary, profile-marker-diff, alloc-stack-summary, nunit-failures and frame-diff on synthetic input.
usage: python tests/test_small_tools.py   (frame-diff is skipped without Pillow)"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(tool, *args):
    out = subprocess.run([sys.executable, str(ROOT / tool), *map(str, args)], capture_output=True, text=True)
    if out.returncode:
        raise AssertionError(out.stderr)
    return out.stdout


class SmallTools(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_presentmon_summary(self):
        frames = self.dir / 'frames.csv'
        frames.write_text('MsBetweenPresents,PresentMode\n' + '10,Hardware\n' * 99 + '50,Hardware\n')
        out = run('presentmon-summary.py', frames, 20)
        self.assertIn('frames=100', out)
        self.assertIn('>= 20.0 ms: 1', out)

    def test_profile_marker_diff(self):
        header = 'marker,inclusiveMsPerFrame,maxCallMs,calls\n'
        (self.dir / 'a.csv').write_text(header + 'Main Thread/PlayerLoop,2.0,3,100\nMain Thread/Physics,0.5,1,100\n')
        (self.dir / 'b.csv').write_text(header + 'Main Thread/PlayerLoop,3.0,4,200\nMain Thread/Physics,1.5,2,400\n')
        out = run('profile-marker-diff.py', self.dir / 'a.csv', self.dir / 'b.csv')
        self.assertIn('+1.000', out)
        self.assertIn('1.0->2.0', out)  # Physics calls per frame, though the captures differ in length

    def test_alloc_stack_summary(self):
        allocs = self.dir / 'allocs.csv'
        allocs.write_text('allocatedBytesPerFrame,stack\n'
                          '300,Game.dll!My.Game.Spawner.Spawn() -> Game.dll!My.Game.Loop.Tick()\n'
                          '100,Game.dll!My.Game.Hud.Draw() -> native\n')
        out = run('alloc-stack-summary.py', allocs, '--strip', 'My.Game.')
        self.assertIn('total 400 B/frame', out)
        self.assertIn('75.0%  Spawner.Spawn()', out)

    def test_nunit_failures(self):
        xml = self.dir / 'results.xml'
        xml.write_text('<test-run><test-case fullname="Ns.Fixture(1).Works" name="Works" result="Failed" duration="0.1">'
                       '<failure><message>Expected 1 but was 2</message>'
                       '<stack-trace>at Ns.Fixture.Works () [0x00001] in /p/Assets/Tests/Fixture.cs:12</stack-trace>'
                       '</failure></test-case><test-case fullname="Ns.Other.Fine" result="Passed"/></test-run>')
        self.assertIn('Assets/Tests/Fixture.cs:12', run('nunit-failures.py', xml))
        self.assertIn('Ns.Fixture(1)', run('nunit-failures.py', xml, '--by-class'))

    def test_frame_diff(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest('Pillow is not installed')
        Image.new('RGB', (4, 4), (0, 0, 0)).save(self.dir / 'a.png')
        b = Image.new('RGB', (4, 4), (0, 0, 0))
        b.putpixel((0, 0), (255, 255, 255))
        b.save(self.dir / 'b.png')
        out = run('frame-diff.py', self.dir / 'a.png', self.dir / 'b.png', '--out', self.dir / 'strips')
        self.assertIn('15.94  255   6.25%', out)  # one of 16 pixels changed fully
        self.assertTrue((self.dir / 'strips' / 'a.png-compare.png').is_file())


if __name__ == '__main__':
    unittest.main()
