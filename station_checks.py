"""Check public station response headers. Never request a stream body."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.client import HTTPConnection, HTTPException
import ipaddress
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit

PLAYBACK = ('無法播放', '沒有聲音', '播放中斷', '瀏覽器播放錯誤')


def timestamp():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def head(url, timeout):
    target = urlsplit(url)
    secure = target.scheme == 'https'
    port = target.port or (443 if secure else 80)
    host = target.hostname
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise socket.gaierror()
    # Connect to the checked IP, not a second DNS lookup. Apply on every hop.
    for entry in addresses:
        ip = ipaddress.ip_address(entry[4][0])
        if not ip.is_global or ip.is_multicast:
            raise ValueError('跳過非公開網路位址')
    conn = HTTPConnection(host, port, timeout=timeout)
    try:
        conn.sock = socket.create_connection((addresses[0][4][0], port), timeout=timeout)
        if secure:
            conn.sock = ssl.create_default_context().wrap_socket(conn.sock, server_hostname=host)
        path = target.path or '/'
        if target.query:
            path += '?' + target.query
        conn.request('HEAD', path, headers={'Host': target.netloc, 'Cache-Control': 'no-cache',
                                            'User-Agent': 'KindleCalendar/1.0', 'Connection': 'close'})
        with conn.getresponse() as res:
            mime = res.getheader('Content-Type', '').split(';')[0].strip().lower()
            return res.status, mime, res.getheader('Location')
    finally:
        conn.close()


def classify(url, validate):
    deadline = time.monotonic() + 12
    for _ in range(5):
        url = validate(url)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError()
        code, mime, location = head(url, min(5, remaining))
        if code in (301, 302, 303, 307, 308) and location:
            url = urljoin(url, location)
            continue
        if code in (403, 405, 501):
            return 'unknown', f'HTTP {code}，請手動試播確認'
        if not 200 <= code < 300:
            return 'fail', f'HTTP {code}'
        if code in (204, 205) or mime in ('text/html', 'application/xhtml+xml'):
            return 'fail', f'HTTP {code}，回傳網頁或空白內容'
        if not mime:
            return 'unknown', f'HTTP {code}，未提供音訊格式'
        if mime.startswith('audio/') or mime in ('application/vnd.apple.mpegurl', 'application/x-mpegurl'):
            return 'ok', f'HTTP {code} · {mime}'
        return 'unknown', f'HTTP {code} · {mime[:64]}，請試播確認'
    return 'fail', '重新導向次數過多'


def probe(url, validate):
    start = time.monotonic()
    state = 'fail'
    try:
        state, reason = classify(url, validate)
    except socket.gaierror:
        reason = '無法解析主機名稱'
    except TimeoutError:
        reason = '連線逾時'
    except ssl.SSLError:
        reason = 'HTTPS 連線或憑證失敗'
    except (HTTPException, OSError):
        reason = '連線失敗或回應無效'
    except ValueError as exc:
        state, reason = 'unknown', str(exc)
    return dict(time=timestamp(), state=state, reason=reason, ms=round((time.monotonic()-start)*1000))


def run(urls, validate):
    with ThreadPoolExecutor(max_workers=6) as pool:
        return dict(zip(urls, pool.map(lambda url: probe(url, validate), urls)))


def record(history, item, event):
    row = history.setdefault(item['url'], dict(url=item['url'], checks=0, failures=0, streak=0, events=[]))
    row['name'] = item['name']
    row['events'] = [event] + row['events'][:19]
    state = event['state']
    if state == 'playback':
        row['playback'] = event
    elif state == 'resolved':
        row.pop('playback', None)
        row['streak'] = 0
    else:
        row['last'] = event
        row['checks'] += 1
        if state == 'fail':
            row['failures'] += 1
            row['streak'] += 1
        else:
            row['streak'] = 0
    row['problem'] = bool(row.get('playback') or row['streak'])
