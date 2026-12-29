"""USB tests use a temporary directory only. No hardware is opened."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import kindle_usb as usb


class UpdateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.drive = root / 'disk'
        self.dist = root / 'dist'
        self.backups = root / 'backups'
        self.volumes = [(self.drive, 42)]
        for key, value in dict(ROOT=root, DIST=self.dist, BACKUPS=self.backups,
                               SOURCES=['source'], devices=lambda: self.volumes).items():
            mock = patch.object(usb, key, value)
            mock.start()
            self.addCleanup(mock.stop)
        (root / 'source').write_text('source')
        for folder, version in [(self.drive, 'v.0.4.0'), (self.dist, 'v.0.4.1')]:
            (folder / 'meishan').mkdir(parents=True)
            for file in usb.FILES:
                (folder / file).write_text(version + file)
            (folder / 'emergency.sh').write_text('APP_ID="com.meishan.clock"')
            (folder / 'meishan/config.xml').write_text('<widget id="com.meishan.clock"/>')
        (self.drive / 'system').mkdir()
        (self.drive / 'system/version.txt').write_text(usb.FIRMWARE)
        (self.drive / 'meishan/radio.log').write_text('preserve')
        (self.dist / 'build.json').write_text(json.dumps({
            'source': usb.signature(root, usb.SOURCES), 'package': usb.signature(self.dist, usb.FILES)}))
        self.original = usb.signature(self.drive, usb.FILES)
        self.token = usb.status()['token']
        self.assertTrue(self.token)

    def test_backup_and_verified_update(self):
        backup = Path(usb.deploy(self.token))
        self.assertEqual(usb.signature(backup, usb.FILES), self.original)
        self.assertEqual(usb.signature(self.drive, usb.FILES), usb.signature(self.dist, usb.FILES))
        self.assertEqual((self.drive / 'meishan/radio.log').read_text(), 'preserve')
        self.assertTrue((self.drive / 'meishan/restart').exists())
        self.assertFalse(usb.status()['token'])

    def test_first_update_with_a_new_file(self):
        new = self.drive / 'meishan/radio-stream'
        new.unlink()
        usb.deploy(usb.status()['token'])
        self.assertEqual(usb.signature(self.drive, usb.FILES), usb.signature(self.dist, usb.FILES))

    def test_failed_first_update_removes_the_new_file(self):
        new = self.drive / 'meishan/radio-stream'
        new.unlink()
        before = usb.signature(self.drive, usb.installed(self.drive))
        token = usb.status()['token']
        with patch.object(Path, 'touch', side_effect=OSError), self.assertRaises(ValueError):
            usb.deploy(token)
        self.assertFalse(new.exists())
        self.assertEqual(usb.signature(self.drive, usb.installed(self.drive)), before)

    def test_no_device_wrong_device_or_duplicate(self):
        for volumes in ([], [(self.drive, 43)], self.volumes * 2):
            with patch.object(usb, 'devices', return_value=volumes), self.assertRaises(ValueError):
                usb.deploy(self.token)
        (self.drive / 'system/version.txt').write_text('wrong')
        with self.assertRaises(ValueError):
            usb.deploy(self.token)
        self.assertFalse(self.backups.exists())

    def test_pending_installer_stale_build_or_restart(self):
        for file in ('update.BIN', 'meishan/restart'):
            path = self.drive / file
            path.touch()
            with self.assertRaises(ValueError):
                usb.deploy(self.token)
            path.unlink()
        (self.dist / 'meishan/index.html').write_text('changed')
        with self.assertRaises(ValueError):
            usb.deploy(self.token)
        self.assertFalse(self.backups.exists())

    def test_restore_on_partial_failure(self):
        replace = Path.replace
        def fail_one(path, dest):
            if path.name == 'radio.sh':
                raise OSError('simulated transfer error')
            return replace(path, dest)
        with patch.object(Path, 'replace', fail_one), self.assertRaisesRegex(ValueError, '已還原'):
            usb.deploy(self.token)
        self.assertEqual(usb.signature(self.drive, usb.FILES), self.original)
        self.assertFalse((self.drive / 'meishan/restart').exists())
