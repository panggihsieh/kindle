"""Local CAD page for the typewriter dock. Run: python gui.py  (needs the cad command)

pack.py turns it into a Windows program that needs neither Python nor cad.
"""
import io
import json
import os
import re
import runpy
import shutil
import socket
import subprocess
import sys
import threading
import tomllib
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKED = getattr(sys, 'frozen', False)
BUILD = Path(os.environ['LOCALAPPDATA'])/'Kindle-Typewriter-CAD' if PACKED else HERE/'build'
PORT = 8770
# name: (label, smallest, largest)
FIELDS = {
    'kindle.height': ('閱讀器長度', 130, 260),
    'kindle.width': ('閱讀器寬度', 110, 170),
    'kindle.thickness': ('閱讀器厚度', 7, 18),
    'kindle.slot_depth': ('閱讀器凹槽深度', 4, 12),
    'kindle.home_button': ('Home 鍵高度', 0, 20),
    'kindle.screen_bottom': ('螢幕下緣高度', 0, 90),
    'bank.height': ('電池長度', 70, 220),
    'bank.width': ('電池寬度', 45, 100),
    'bank.depth': ('電池厚度', 10, 38),
    'bank.grip': ('電池凹槽深度', 15, 90),
    'print.expansion': ('膨脹係數', 0, 0.5),
}
FILES = {'body': 'Kindle-typewriter-body.stl', 'roller': 'Kindle-typewriter-roller.stl',
         'fit-test': 'Kindle-typewriter-fit-test.stl'}
SCRIPTS = ('three.module.min.js', 'OrbitControls.js', 'STLLoader.js', 'RoundedBoxGeometry.js')
KEEP = 40                                    # built sizes kept on disk
SLOTS = threading.Semaphore(3)               # models built at the same time
LOCKS = {}                                   # one lock per size


def defaults():
    p = tomllib.loads((HERE/'params.toml').read_text(encoding='utf-8'))
    return {n: p[n.split('.')[0]][n.split('.')[1]] for n in FIELDS}


def check(values):
    if not isinstance(values, dict) or set(values) != set(FIELDS):
        raise ValueError('數值不完整')
    out = {}
    for n, (label, low, high) in FIELDS.items():
        v = values[n]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not low <= v <= high:
            raise ValueError(f'{label}要在 {low} 到 {high} mm 之間')
        out[n] = round(float(v), 2)
    return out


def folder(values):
    return BUILD/'_'.join(f'{values[n]:g}' for n in FIELDS)


def warnings(d):
    out = []
    hit = d['clash']
    if d['bank']['grip'] > d['bank']['height']-20:
        out.append('電池凹槽太深，電池會不好拿取。')
    if hit.get('home_button', [0, 0])[1] > 40:
        out.append('閱讀器凹槽太深，滾筒會擋到 Home 鍵。')
    if sum(hit['screen']) > .1:
        out.append('閱讀器凹槽太深，滾筒會擋到螢幕。')
    if sum(hit['plug']) > .1:
        out.append('充電插頭的空間不足。')
    return out


def ready(out):
    """False when the design or its other settings changed after this copy was made."""
    newest = max((HERE/f).stat().st_mtime for f in ('dock.py', 'params.toml'))
    done = out/'done'
    return done.exists() and done.stat().st_mtime >= newest


def build(values):
    out = folder(values)
    with LOCKS.setdefault(out.name, threading.Lock()):
        if not ready(out):
            with SLOTS:
                run(values, out)
                prune()
        d = json.loads((out/'layout.json').read_text(encoding='utf-8'))
    return dict(id=out.name, layout=d, warnings=warnings(d))


def run(values, out):
    if PACKED:
        command = [sys.executable, '--dock']
    else:
        cad = shutil.which('cad') or shutil.which('cad', path=str(Path.home()/'.local/bin'))
        if not cad:
            raise RuntimeError('找不到 cad 指令')
        command = [cad, 'run', 'dock.py']
    out.mkdir(parents=True, exist_ok=True)
    (out/'done').unlink(missing_ok=True)
    env = dict(os.environ, DOCK_SET=json.dumps(values), DOCK_OUT=str(out), PYTHONIOENCODING='utf-8')
    r = subprocess.run(command, cwd=HERE, env=env, capture_output=True,
                       text=True, encoding='utf-8', errors='replace', timeout=300)
    if r.returncode:
        raise RuntimeError('建模失敗：' + (r.stderr.strip().splitlines() or ['未知錯誤'])[-1])
    (out/'done').touch()


def blender():
    found = shutil.which('blender')
    if found:
        return found
    folder = Path(os.environ.get('ProgramFiles', 'C:/Program Files'))/'Blender Foundation'
    found = sorted(folder.glob('*/blender.exe'), key=lambda p: [int(n) for n in re.findall(r'\d+', p.parent.name)])
    return str(found[-1]) if found else None


def picture(out):
    png = out/'front.png'
    with LOCKS.setdefault(out.name, threading.Lock()):
        newest = max(f.stat().st_mtime for f in (out/'done', HERE/'render.py', HERE/'screen.png', HERE/'devices.json'))
        if not png.exists() or png.stat().st_mtime < newest:
            app = blender()
            if not app:
                raise RuntimeError('找不到 Blender，請先安裝')
            png.unlink(missing_ok=True)
            with SLOTS:
                subprocess.run([app, '-b', '-P', str(HERE/'render.py')], cwd=out, env=dict(os.environ, DOCK_OUT=str(out)),
                               capture_output=True, timeout=300)
            if not png.exists():
                raise RuntimeError('Blender 沒有產生圖片')
        return png.read_bytes()


def listed():
    """Default settings with the size of each listed reader."""
    for d in json.loads((HERE/'devices.json').read_text(encoding='utf-8')):
        yield check({n: d.get(n.split('.')[1], v) if n.startswith('kindle.') else v for n, v in defaults().items()})


def prune():
    """Drop the oldest finished sizes, but never the listed readers."""
    keep = {folder(v).name for v in listed()}
    old = sorted((p for p in BUILD.glob('*/done') if p.parent.name not in keep), key=lambda p: p.stat().st_mtime)
    for p in old[:-KEEP]:
        shutil.rmtree(p.parent, ignore_errors=True)


def prepare():
    """Build the listed readers ahead of time, so that choosing one is immediate."""
    for values in listed():
        try:
            build(values)
        except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as e:
            print('預先建模沒有完成：', e, flush=True)


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, body, kind='application/json; charset=utf-8', name=None):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        if name:
            self.send_header('Content-Disposition', f'attachment; filename="{name}"')
        self.end_headers()
        self.wfile.write(body)

    def local(self):
        """Refuse other web sites, also through DNS rebinding."""
        host = self.headers.get('Host', '')
        ok = host in (f'127.0.0.1:{PORT}', f'localhost:{PORT}')
        return ok and self.headers.get('Origin', f'http://{host}') == f'http://{host}'

    def do_GET(self):
        if not self.local():
            return self.reply(403, {'error': 'forbidden'})
        path = self.path.split('?')[0]
        if path == '/':
            return self.reply(200, (HERE/'gui.html').read_bytes(), 'text/html; charset=utf-8')
        if path == '/api/fields':
            now = defaults()
            return self.reply(200, [dict(name=n, label=f[0], min=f[1], max=f[2], value=now[n])
                                    for n, f in FIELDS.items()])
        if path.startswith('/three/') and path[7:] in SCRIPTS:
            return self.reply(200, (HERE/'three'/path[7:]).read_bytes(), 'text/javascript; charset=utf-8')
        if path == '/screen.png':
            return self.reply(200, (HERE/'screen.png').read_bytes(), 'image/png')
        if path == '/api/devices':
            return self.reply(200, (HERE/'devices.json').read_bytes())
        parts = path.strip('/').split('/')
        ready = BUILD.exists() and {p.name for p in BUILD.iterdir() if (p/'done').exists()}
        if len(parts) == 3 and parts[0] == 'files' and ready and parts[1] in ready:
            out = BUILD/parts[1]
            if parts[2] in FILES:
                name = FILES[parts[2]]
                return self.reply(200, (out/name).read_bytes(), 'model/stl', name)
            if parts[2] == 'picture':
                try:
                    return self.reply(200, picture(out), 'image/png')
                except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
                    return self.reply(500, {'error': str(e)})
            if parts[2] == 'both':
                data = io.BytesIO()
                with zipfile.ZipFile(data, 'w', zipfile.ZIP_DEFLATED) as z:
                    for part in ('body', 'roller'):
                        z.write(out/FILES[part], FILES[part])
                    z.write(HERE/'ATTRIBUTION.txt', 'ATTRIBUTION.txt')
                return self.reply(200, data.getvalue(), 'application/zip', f'Kindle-typewriter-{out.name}.zip')
        self.reply(404, {'error': 'not found'})

    def do_POST(self):
        if not self.local() or self.path != '/api/build':
            return self.reply(403, {'error': 'forbidden'})
        try:
            size = int(self.headers.get('Content-Length', 0))
            values = check(json.loads(self.rfile.read(min(size, 4096))))
        except ValueError as e:
            return self.reply(400, {'error': str(e)})
        try:
            self.reply(200, build(values))
        except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
            self.reply(500, {'error': str(e)})

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='replace')
    if '--dock' in sys.argv:                 # the packaged program builds one size
        runpy.run_path(str(HERE/'dock.py'), run_name='__main__')
        sys.exit()
    url = f'http://127.0.0.1:{PORT}/'
    with socket.socket() as s:               # Windows lets two servers share a port
        s.settimeout(1)
        if s.connect_ex(('127.0.0.1', PORT)) == 0:
            print('已經在執行：' + url)
            if '--no-browser' not in sys.argv:
                webbrowser.open(url)
            sys.exit()
    server = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print('打字機支架 CAD：' + url, flush=True)
    print('關閉這個視窗就會結束程式。', flush=True)
    threading.Thread(target=prepare, daemon=True).start()
    if '--no-browser' not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()
