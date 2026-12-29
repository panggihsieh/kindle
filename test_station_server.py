"""Check the station editor without touching the real catalog or opening streams."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import station_server as app


class StationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        app.save(self.folder / app.LIVE, [dict(name='A', url='http://a.example/live', group='音樂', region='')])
        app.save(self.folder / app.PENDING, [])
        self.new = dict(action='add', url='https://B.example:443/stream.mp3?radio=1&v=2')

    def test_review_and_reload(self):
        data = app.catalog(self.folder, self.new)
        self.assertEqual(data['pending'][0]['name'], 'b.example')
        self.assertEqual(len(data['live']), 1)
        with self.assertRaises(ValueError):
            app.catalog(self.folder, dict(self.new, action='approve'))
        app.catalog(self.folder, dict(self.new, action='approve', heard=True))
        data = app.catalog(self.folder)
        self.assertEqual(data['pending'], [])
        self.assertEqual(data['live'][1]['url'], 'https://b.example/stream.mp3?radio=1&v=2')

    def test_reject_duplicates_and_invalid_input(self):
        data = app.catalog(self.folder, self.new)
        for url in ('http://A.example:80/live', data['pending'][0]['url'], 'file:///abc',
                    'http://x:y@radio.example/', 'http://127.0.0.1/ClockTest.mp3', 'http://',
                    'http://example.com/a\nb', 'http://a.example:99999/a', 'http://[bad'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                app.catalog(self.folder, dict(action='add', url=url))
        for name in ('A', '<b>test</b>', 'x' * 41):
            with self.assertRaises(ValueError):
                app.catalog(self.folder, dict(action='add', url='http://c.example/live', name=name))
        self.assertEqual(app.catalog(self.folder), data)

    def test_http(self):
        with patch.object(app, 'DATA', self.folder), app.ThreadingHTTPServer(('127.0.0.1', 0), app.Handler) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                origin = f'http://127.0.0.1:{server.server_port}'
                url = origin + '/api/stations'
                def post(source):
                    headers = {'Content-Type': 'application/json', 'Origin': source}
                    body = json.dumps(dict(self.new, name='測試台', group='台灣')).encode()
                    with urlopen(Request(url, body, headers), timeout=3) as response:
                        return json.load(response)
                with self.assertRaises(HTTPError) as error:
                    post('https://unrelated.example')
                self.assertEqual(error.exception.code, 403)
                self.assertEqual(post(origin)['pending'][0]['name'], '測試台')
                with urlopen(url, timeout=3) as response:
                    self.assertEqual(json.load(response), app.catalog(self.folder))
            finally:
                server.shutdown()

    def test_bulk_failures_and_recovery(self):
        checks = app.station_checks
        rows = app.catalog(self.folder, self.new)
        live, pending = rows['live'][0]['url'], rows['pending'][0]['url']
        def response(url, timeout):
            if url == live:
                return 405, '', None
            raise TimeoutError()
        with patch.object(checks, 'head', side_effect=response):
            for i in range(2):
                result = app.catalog(self.folder, {'action': 'test'})
                self.assertEqual(result['pending'], rows['pending'])
                self.assertEqual(result['live'], rows['live'])
                self.assertFalse(result['health'][live]['problem'])
                self.assertEqual(result['health'][pending]['streak'], i+1)
        self.assertTrue(app.catalog(self.folder)['health'][pending]['problem'])
        with patch.object(checks, 'head', return_value=(200, 'audio/aac', None)):
            record = app.catalog(self.folder, {'action': 'test'})['health'][pending]
        self.assertFalse(record['problem'])
        self.assertEqual((record['checks'], record['failures'], record['streak']), (3, 2, 0))
        self.assertEqual(record['events'][1]['reason'], '連線逾時')

    def test_playback_issue_survives_success_and_requires_confirmation(self):
        row = app.catalog(self.folder, self.new)['pending'][0]
        url = row['url']
        flag = dict(action='playback', url=url, reason='沒有聲音')
        app.catalog(self.folder, flag)
        with patch.object(app.station_checks, 'head', return_value=(200, 'audio/mpeg', None)):
            result = app.catalog(self.folder, {'action': 'test'})
        self.assertTrue(result['health'][url]['problem'])
        with self.assertRaises(ValueError):
            app.catalog(self.folder, dict(action='approve', url=url, heard=True))
        self.assertFalse(app.catalog(self.folder, dict(action='resolve', url=url))['health'][url]['problem'])
        app.catalog(self.folder, flag)
        remove = dict(action='remove', url=url, name=row['name'])
        with self.assertRaises(ValueError):
            app.catalog(self.folder, remove)
        after = app.catalog(self.folder, dict(remove, confirmed=True))
        self.assertEqual(after['pending'], [])
        self.assertEqual(len(after['live']), 1)
        self.assertIn(url, (self.folder / app.CHECKS).read_text(encoding='utf8'))
        live = after['live'][0]
        app.catalog(self.folder, dict(flag, url=live['url']))
        with self.assertRaises(ValueError):
            app.catalog(self.folder, dict(live, action='remove', confirmed=True))

    def test_redirect_keeps_head_and_rejects_private_destination(self):
        checks = app.station_checks
        with patch.object(checks, 'head', return_value=(302, '', 'http://localhost/test')) as head:
            result = checks.probe('https://example.org/radio', app.stream_url)
        self.assertEqual(head.call_count, 1)
        self.assertEqual(result['state'], 'unknown')
        with patch.object(checks.socket, 'getaddrinfo', return_value=[(0,0,0,'',('192.168.1.1',80))]), \
             patch.object(checks.socket, 'create_connection') as connect:
            self.assertEqual(checks.probe('http://example.org/live', app.stream_url)['state'], 'unknown')
            connect.assert_not_called()
        with patch.object(checks, 'head', return_value=(404, 'text/html', None)):
            self.assertEqual(checks.probe('http://example.org/live', app.stream_url)['state'], 'fail')
