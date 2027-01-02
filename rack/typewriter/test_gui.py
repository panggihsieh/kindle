"""Checks a running gui.py: builds a size, then measures it back from the downloaded STL."""
import io, json, math, struct, unittest, urllib.error, urllib.request, zipfile

import gui

URL = 'http://127.0.0.1:8770'
SIZE = {'kindle.screen_bottom': 26.5, 'kindle.home_button': 0, 'kindle.height': 180, 'bank.height': 130, 'kindle.width': 124, 'bank.width': 60, 'kindle.thickness': 11.2, 'kindle.slot_depth': 6.5, 'bank.depth': 22.4, 'bank.grip': 50, 'print.expansion': 0.2}


def post(values, path='/api/build', **headers):
    r = urllib.request.Request(URL+path, json.dumps(values).encode(), headers)
    try:
        with urllib.request.urlopen(r, timeout=200) as a:
            return a.status, json.load(a)
    except urllib.error.HTTPError as e:
        return e.code, json.load(e)


class Gui(unittest.TestCase):
    def test_sizes_reach_the_stl(self):
        code, d = post(SIZE)
        self.assertEqual(code, 200, d)
        with urllib.request.urlopen(f'{URL}/files/{d["id"]}/v1') as a:
            z = zipfile.ZipFile(io.BytesIO(a.read()))
        self.assertEqual(z.namelist(), ['Kindle-typewriter-body.stl', 'Kindle-typewriter-roller.stl', 'Kindle-typewriter-fit-test.stl', 'ATTRIBUTION.txt'])
        raw = z.read('Kindle-typewriter-body.stl')
        self.assertEqual(len(raw), 84+50*struct.unpack('<I', raw[80:84])[0])
        v = {f[i:i+3] for f in struct.iter_unpack('<12fH', raw[84:]) for i in (3, 6, 9)}
        L = d['layout']
        t = math.radians(L['kindle']['tilt'])
        # Slot: corners of its floor, on the side walls.
        side = 62+.5+.2
        local = [((y-L['back_y'])*math.cos(t)-(z-L['slot_z'])*math.sin(t), (y-L['back_y'])*math.sin(t)+(z-L['slot_z'])*math.cos(t), z)
                 for x, y, z in v if abs(x-side) < .01]
        floor = [(a, z) for a, h, z in local if abs(h) < .02]
        self.assertAlmostEqual(-min(floor)[0], 11.2+2*(.4+.2), 1)
        self.assertAlmostEqual(L['lip']-min(floor)[1], SIZE['kindle.slot_depth'], 1)
        self.assertTrue(any(abs(z-L['lip']) < .01 for _, _, z in local))
        # Pocket: the inner wall ends 1 mm (corner radius) before the front and back faces.
        # Measured on the left, the right side has the opening for the Type-C plug.
        wall = -(30+.5+.2)
        near = min(abs(y-L['bank_y']) for x, y, z in v if abs(x-wall) < .01 and abs(z-L['bank_z']) < .01)
        self.assertAlmostEqual(2*(near+1), 22.4+2*(.5+.2), 1)
        self.assertAlmostEqual(max(z for x, y, z in v if y > L['bank_y'])-L['bank_z'], SIZE['bank.grip'], 1)
        half = L['port']['width']/2
        hole = {round(y-L['bank_y'], 2) for x, y, z in v if abs(x+wall) < .01 and abs(z-L['bank_z']) < .01}
        self.assertTrue({-half, half} <= hole)
        self.assertLess(sum(L['clash']['type_c']), .01)

    def test_two_part_body(self):
        code, d = post(SIZE)
        self.assertEqual(code, 200, d)
        with urllib.request.urlopen(f'{URL}/files/{d["id"]}/v3') as a:
            z = zipfile.ZipFile(io.BytesIO(a.read()))
        self.assertEqual(z.namelist(), [gui.FILES[n] for n in gui.ZIPS['v3']]+['ATTRIBUTION.txt'])
        y = {}
        for name in ('reader', 'charger'):
            raw = z.read(gui.FILES[name])
            self.assertEqual(len(raw), 84+50*struct.unpack('<I', raw[80:84])[0])
            y[name] = [f[i] for f in struct.iter_unpack('<12fH', raw[84:]) for i in (4, 7, 10)]
        # The rails of the charger reach 5 mm into the reader. Gap: 0.1 + 2 x 0.2 mm expansion.
        self.assertAlmostEqual(max(y['reader'])-min(y['charger']), 5, 1)

    def test_pen_cup(self):
        with urllib.request.urlopen(URL+'/api/cup') as a:
            usual = json.load(a)
        self.assertEqual(set(usual), {'width', 'depth', 'gap', 'cells'})
        cup = dict(width=141, depth=70.5, gap=.3, cells='2:1')
        code, d = post(dict(dock=SIZE, cup=cup), '/api/cup')
        self.assertEqual(code, 200, d)
        self.assertFalse(d['foot'])
        dock = gui.folder(gui.check(SIZE)).name
        with urllib.request.urlopen(f'{URL}/files/{dock}/cup/{d["id"]}/zip') as a:
            z = zipfile.ZipFile(io.BytesIO(a.read()))
        self.assertEqual(z.namelist(), [gui.FILES[n] for n in gui.ZIPS['v1']]+[gui.CUP_FILES['pen-cup'], 'ATTRIBUTION.txt'])
        v = {f[i:i+3] for f in struct.iter_unpack('<12fH', z.read(gui.CUP_FILES['pen-cup'])[84:]) for i in (3, 6, 9)}
        for axis, size in enumerate((141, 70.5+1.2, 100)):        # 1.2: frame of the cable channel, in front
            self.assertAlmostEqual(max(p[axis] for p in v)-min(p[axis] for p in v), size, 2)
        # Opening around the cradles, above the wider mouth: battery + its clearances + 8 mm of cradle walls + the gap.
        left = max(x for x, y, z in v if x < 0 and abs(y) < 12.5 and abs(z-.6) < .01)
        self.assertAlmostEqual(-left, (60+2*(.5+.2)+8)/2+.3, 1)
        for bad in ({}, dict(cup, cells='1:2:3:4:5'), dict(cup, cells='../x'), dict(cup, width=300), dict(cup, gap='0')):
            self.assertEqual(post(dict(dock=SIZE, cup=bad), '/api/cup')[0], 400, bad)
        self.assertEqual(post(dict(dock=SIZE, cup=dict(cup, cells='1:1:20')), '/api/cup')[0], 500)      # a cell too narrow
        for path in (f'/files/{dock}/cup/../body', f'/files/{dock}/cup/{d["id"]}/pen-cup-foot', f'/files/{dock}/cup/x/zip'):
            with self.assertRaises(urllib.error.HTTPError, msg=path):
                urllib.request.urlopen(URL+path)

    def test_device_list_matches_the_readme(self):
        with urllib.request.urlopen(URL+'/api/devices') as a:
            devices = json.load(a)
        self.assertEqual(len(devices), 10)
        with open('README.md', encoding='utf-8') as f:
            text = f.read()
        for d in devices:
            self.assertIn(f'| {d["name"]} | {d["height"]:g} | {d["width"]:g} | {d["thickness"]:g} |', text)

    def test_page_works_without_the_internet(self):
        with urllib.request.urlopen(URL+'/') as a:
            page = a.read().decode()
        self.assertNotIn('cdn.', page)
        for path in ('screen.png', 'three/three.module.min.js', 'three/OrbitControls.js', 'three/STLLoader.js', 'three/RoundedBoxGeometry.js'):
            with urllib.request.urlopen(f'{URL}/{path}') as a:
                self.assertGreater(len(a.read()), 1000, path)

    def test_app_plays_only_listed_stations(self):
        with urllib.request.urlopen(URL+'/app/') as a:
            page = a.read().decode()
        self.assertIn("sound.play()", page)
        self.assertNotIn('STATIONS,', page)
        for path in ('/radio/0', '/radio/999', '/radio/x', '/app/../gui.py', '/app/radio.sh'):
            with self.assertRaises(urllib.error.HTTPError, msg=path):
                urllib.request.urlopen(URL+path)

    def test_audio_is_taken_out_of_a_segment(self):
        packet = lambda start, body: b'G' + bytes([start << 6 | 1, 0, 0x10]) + body.ljust(184, b'A')
        first = b'\0\0\1\xc0\0\0\x80\0\0'
        other = b'G\x00\x11\x10' + b'B'*184
        self.assertEqual(gui.audio_of(packet(1, first) + other + packet(0, b'')), b'A'*(175+184))

    def test_bad_input_and_other_sites_are_refused(self):
        for bad in ({}, [], dict(SIZE, **{'kindle.thickness': 99}), dict(SIZE, **{'bank.depth': '20'}), dict(SIZE, x=1)):
            self.assertEqual(post(bad)[0], 400, bad)
        self.assertEqual(post(SIZE, Origin='http://example.com')[0], 403)
        self.assertEqual(post(SIZE, Host='example.com')[0], 403)
        for path in ('/files/../params.toml', '/files/x/body', '/dock.py', '/three/LICENSE', '/three/../gui.py'):
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(URL+path)


if __name__ == '__main__':
    unittest.main()
