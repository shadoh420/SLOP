"""q3-bsp-inspect.py on a synthetic one-brush BSP (a 64-unit solid cube at the origin). usage: python -m unittest tests.test_q3_bsp_inspect"""
import importlib.util
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

TOOL = Path(__file__).resolve().parent.parent / 'q3-bsp-inspect.py'


def synthetic_bsp():
    ents = (b'{\n"classname" "worldspawn"\n"music" "music/intro.wav music/loop.wav"\n}\n'
            b'{\n"classname" "info_player_deathmatch"\n"origin" "32 32 100"\n}\n'
            b'{\n"classname" "target_speaker"\n"noise" "sound/hum"\n}\n'
            b'{\n"classname" "trigger_multiple"\n"target" "door1"\n}\n\0')
    shader = b'textures/test/cube'.ljust(64, b'\0') + struct.pack('<ii', 0, 1)
    planes = b''.join(struct.pack('<4f', *p) for p in
                      [(1, 0, 0, 64), (-1, 0, 0, 0), (0, 1, 0, 64), (0, -1, 0, 0), (0, 0, 1, 64), (0, 0, -1, 0)])
    model = struct.pack('<6f4i', 0, 0, 0, 64, 64, 64, 0, 0, 0, 1)
    brush = struct.pack('<3i', 0, 6, 0)
    sides = b''.join(struct.pack('<2i', i, 0) for i in range(6))
    lumps = {0: ents, 1: shader, 2: planes, 7: model, 8: brush, 9: sides}
    offset, directory, body = 8 + 17 * 8, b'', b''
    for i in range(17):
        data = lumps.get(i, b'')
        directory += struct.pack('<ii', offset + len(body), len(data))
        body += data
    return b'IBSP' + struct.pack('<i', 46) + directory + body


def run(*args):
    out = subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


class Q3BspInspect(unittest.TestCase):
    def test_synthetic_cube(self):
        with tempfile.TemporaryDirectory() as tmp:
            checks(Path(tmp))


def checks(tmp):
    path = tmp / 'cube.bsp'
    path.write_bytes(synthetic_bsp())
    pak = tmp / 'assets.pk3'
    with zipfile.ZipFile(pak, 'w') as z:
        z.writestr('textures/test/cube.tga', b'x')
        z.writestr('sound/hum.wav', b'x')
    missing = run('missing', str(path), '--paks', str(pak))
    # music names two tracks; the bare speaker name "sound/hum" resolves to sound/hum.wav
    assert '0 not found; 3 entity files, 2 not found' in missing and 'music/intro.wav' in missing and 'music/loop.wav' in missing, missing
    assert 'brushes 1, sides 6' in run('stats', str(path))
    assert 'origin=32 32 100' in run('ents', str(path))
    inside = run('at', str(path), '32', '32', '32')
    assert 'brush 0 model 0 textures/test/cube contents=SOLID' in inside and 'bounds (0 0 0) (64 64 64)' in inside, inside
    assert 'nothing at this point' in run('at', str(path), '32', '32', '80')
    assert 'brush 0' in run('at', str(path), '32', '32', '80', '--half', '15', '24')  # a player box at z 80 reaches the top
    assert 'dist 64.000' in run('brush', str(path), '0')
    assert 'target=door1' in run('targets', str(path)) and '1 dangling target(s)' in run('targets', str(path))
    assert 'lightmap pages 0' in run('check', str(path))
    assert '0 stage image(s) not found' in run('shader-images', str(path), '--paks', str(pak))
    spec = importlib.util.spec_from_file_location('q3_bsp_query', TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for bad in (b'IBSP' + struct.pack('<i', 47) + b'\0' * 200, synthetic_bsp()[:-20]):  # wrong version, truncated lump
        try:
            module.Bsp('bad', bad)
            raise AssertionError('accepted a bad file')
        except ValueError:
            pass


if __name__ == '__main__':
    unittest.main()
