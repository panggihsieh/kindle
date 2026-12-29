"""Local maintenance UI, build service, USB updater and radio catalog."""
import argparse
import ipaddress
import json
import re
import socket
import tempfile
import threading
import webbrowser
from urllib.request import urlopen
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import kindle_usb
import station_checks

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'kindle_app'
LIVE = 'stations.json'
PENDING = 'stations_pending.json'
CHECKS = 'station_checks.json'
LOCK = threading.Lock()
TEST_LOCK = threading.Lock()


def field(data, key, limit):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value) > limit or not value.isprintable() or any(c in value for c in '<>'):
        raise ValueError('欄位過長或含有不支援的字元。')
    return value.strip()


def stream_url(value):
    try:
        parsed = urlsplit(value)
        host = parsed.hostname or ''
        port = parsed.port
    except ValueError:
        raise ValueError('請檢查網址和連接埠。') from None
    if (parsed.scheme not in ('http', 'https') or not host or parsed.username is not None
            or not value.isascii() or re.search(r'[\s\\{}#"]', value) or port == 0):
        raise ValueError('請填寫完整的 HTTP 或 HTTPS 串流網址，勿含帳密、空格或片段。')
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if not all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', part) for part in host.split('.')):
            raise ValueError('請檢查主機名稱。') from None
    else:
        if address.is_loopback or address.is_unspecified:
            raise ValueError('本機範例只能試播，請改填 Kindle 可連線的網址。')
    if host == 'localhost' or host.endswith('.localhost'):
        raise ValueError('Kindle 無法連線到電腦的 localhost。')
    authority = f'[{host}]' if ':' in host else host
    if port and port != (80 if parsed.scheme == 'http' else 443):
        authority += f':{port}'
    return parsed._replace(netloc=authority, path=parsed.path or '/').geturl()


def save(path, rows):
    content = '[\n  ' + ',\n  '.join(json.dumps(row, ensure_ascii=False) for row in rows) + '\n]\n'
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(content.encode('utf-8'))
    try:
        Path(tmp.name).replace(path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def test_stations(folder):
    if not TEST_LOCK.acquire(blocking=False):
        raise ValueError('電台測試已在執行，請稍後重新整理。')
    try:
        snapshot = catalog(folder)
        urls = [s['url'] for s in snapshot['live'] + snapshot['pending']]
        # Do not hold the USB/catalog lock during network requests.
        results = station_checks.run(urls, stream_url)
        return catalog(folder, results=results)
    finally:
        TEST_LOCK.release()


def catalog(folder, data=None, *, results=None):
    if isinstance(data, dict) and data.get('action') == 'test':
        return test_stations(folder)
    with LOCK:
        live = json.loads((folder / LIVE).read_text(encoding='utf8'))
        pending = json.loads((folder / PENDING).read_text(encoding='utf8'))
        check_path = folder / CHECKS
        history = {r['url']: r for r in json.loads(check_path.read_text(encoding='utf8'))} if check_path.exists() else {}
        if results is not None:
            for item in live + pending:
                if item['url'] in results:
                    station_checks.record(history, item, results[item['url']])
            save(check_path, history.values())
        if data is not None:
            if not isinstance(data, dict):
                raise ValueError('資料格式不正確。')
            url = stream_url(field(data, 'url', 2048))
            action = data.get('action')
            if action in ('playback', 'resolve', 'remove'):
                item = next((s for s in live + pending if s['url'] == url), None)
                if not item:
                    raise ValueError('電台清單已變更，請重新整理。')
                if action != 'playback' and not history.get(url, {}).get('problem'):
                    raise ValueError('這個電台沒有待處理的問題。')
                if action == 'remove':
                    if data.get('confirmed') is not True or data.get('name') != item['name']:
                        raise ValueError('請核對電台名稱後再移除。')
                    if item in live and len(live) == 1:
                        raise ValueError('請先加入另一台正式電台，以免 Kindle 無台可播。')
                    rows, filename = (live, LIVE) if item in live else (pending, PENDING)
                    rows.remove(item)
                    save(folder / filename, rows)
                else:
                    reason = data.get('reason')
                    if action == 'playback' and reason not in station_checks.PLAYBACK:
                        raise ValueError('請選擇播放問題。')
                    if action == 'resolve':
                        reason = '已手動確認恢復'
                    station_checks.record(history, item, dict(time=station_checks.timestamp(),
                                          state='resolved' if action == 'resolve' else 'playback', reason=reason))
                    save(check_path, history.values())
            elif any(stream_url(s['url']) == url for s in live):
                raise ValueError('這個網址已在正式清單。')
            elif action == 'add':
                if any(stream_url(s['url']) == url for s in pending):
                    raise ValueError('這個網址已在待驗證清單。')
                name = field(data, 'name', 40) or urlsplit(url).hostname[:40]
                if any(s['name'].casefold() == name.casefold() for s in live + pending):
                    raise ValueError('電台名稱重複，請指定其他名稱。')
                pending.insert(0, dict(group=field(data, 'group', 16) or '自訂',
                                       region=field(data, 'region', 12), name=name, url=url))
                save(folder / PENDING, pending)
            elif data.get('action') == 'approve' and data.get('heard') is True:
                row = next((s for s in pending if stream_url(s['url']) == url), None)
                if row is None:
                    raise ValueError('找不到這個待驗證電台，請重新整理。')
                if history.get(row['url'], {}).get('problem'):
                    raise ValueError('請先確認電台已恢復。')
                pending.remove(row)
                save(folder / LIVE, live + [row])
                try:
                    save(folder / PENDING, pending)
                except OSError:
                    save(folder / LIVE, live)
                    raise
                live.append(row)
            else:
                raise ValueError('請先確認已實際聽到電台聲音。')
        return dict(live=live, pending=pending, health={s['url']: history[s['url']]
                    for s in live + pending if s['url'] in history})


class MaintenanceServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR can bind a second writer to the same port.
    allow_reuse_address = not hasattr(socket, 'SO_EXCLUSIVEADDRUSE')

    def server_bind(self):
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Frame-Options', 'SAMEORIGIN')
        super().end_headers()

    def api(self, data=None):
        try:
            if self.path == '/api/maintenance':
                with LOCK:
                    backup = None
                    if data is not None:
                        if data.get('action') == 'build':
                            kindle_usb.build()
                        elif data.get('action') == 'upload' and data.get('confirmed') is True:
                            backup = kindle_usb.deploy(data.get('token'))
                        else:
                            raise ValueError('請先核對裝置並確認操作。')
                    result = kindle_usb.status()
                    if backup:
                        result['backup'] = backup
            else:
                result = catalog(DATA, data)
            status = 200
        except (OSError, json.JSONDecodeError):
            status, result = 500, {'error': '無法讀寫檔案，請檢查專案目錄或 USB 連線。'}
        except ValueError as exc:
            status, result = 400, {'error': str(exc)}
        content = json.dumps(result, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        port = self.server.server_port
        if self.headers.get('Host') == f'localhost:{port}':
            self.send_response(302)
            self.send_header('Location', f'http://127.0.0.1:{port}/' + self.path.lstrip('/'))
            self.end_headers()
            return
        if self.headers.get('Host') != f'127.0.0.1:{port}':
            return self.send_error(403)
        if self.path in ('/api/stations', '/api/maintenance'):
            return self.api()
        if self.path == '/':
            self.path = '/maintenance.html'
        super().do_GET()

    def do_POST(self):
        if self.path not in ('/api/stations', '/api/maintenance'):
            return self.send_error(404)
        origin = f'127.0.0.1:{self.server.server_port}'
        if (self.headers.get('Host') != origin or self.headers.get('Origin') != 'http://' + origin
                or self.headers.get_content_type() != 'application/json'):
            return self.send_error(403)
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 8192:
                return self.send_error(413)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                return self.send_error(400)
        except (ValueError, RecursionError):
            return self.send_error(400)
        self.api(data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true', help='Open the maintenance page')
    args = parser.parse_args()
    url = f'http://127.0.0.1:{args.port}/'
    try:
        server = MaintenanceServer(('127.0.0.1', args.port), Handler)
    except OSError:
        if not args.open:
            raise
        with urlopen(url + 'api/maintenance', timeout=8) as response:
            if json.load(response).get('app') != 'kindle-maintenance':
                raise SystemExit('連接埠已被其他服務使用。')
        webbrowser.open(url)
        raise SystemExit()
    with server:
        print(f'Kindle 維護中心 {url}   Ctrl+C 結束', flush=True)
        if args.open:
            webbrowser.open(url)
        server.serve_forever()
