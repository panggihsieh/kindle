"""Build and update the existing K5 calendar over Windows USB mass storage."""
import ctypes
from contextlib import contextmanager
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import string
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
DIST = ROOT / 'dist'
BACKUPS = Path.home() / 'KindleBackups'
FIRMWARE = 'Kindle 5.3.7.3 (271528 002)'
FILES = ['meishan/' + name for name in (
    'battery.sh', 'birds-short.mp3', 'birds.mp3', 'config.xml', 'insects-short.mp3',
    'insects.mp3', 'radio-stream', 'radio.sh', 'restart_watch.sh', 'stations.txt', 'test.mp3', 'index.html'
)] + ['emergency.sh']
# Added in v.0.4.9: a Kindle with an older version does not have it yet.
NEW = {'meishan/radio-stream'}
SOURCES = ['build_kindle_app.py', 'build_touch.py', 'clock_icons.py', 'kindle.html', 'station_order.js',
           'cities.json', 'LXGWWenKaiTC-Medium.ttf', 'kindle_app/stations.json', 'kindle_app/stations_pending.json',
           'ClockTest.mp3'] + [
    'kindle_app/' + Path(f).name for f in FILES
    if Path(f).name not in {'stations.txt', 'index.html', 'test.mp3'}
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def signature(root, paths):
    return hashlib.sha256(''.join(digest(root / p) for p in paths).encode()).hexdigest()


def installed(root):
    return [name for name in FILES if name not in NEW or os.path.lexists(root / name)]


def description(root):
    html = (root / 'meishan/index.html').read_text(encoding='utf8')
    version = re.search(r'v[.]\d+[.]\d+[.]\d+', html)
    stations = (root / 'meishan/stations.txt').read_text(encoding='utf8').splitlines()
    return dict(version=version[0] if version else '未知版本', count=len(stations))


def build():
    before = signature(ROOT, SOURCES)
    manifest = DIST / 'build.json'
    manifest.unlink(missing_ok=True)
    try:
        result = subprocess.run([sys.executable, '-X', 'utf8', 'build_kindle_app.py'],
                                cwd=ROOT, capture_output=True, timeout=90)
    except subprocess.TimeoutExpired:
        raise ValueError('建置逾時，請再試一次。') from None
    if result.returncode:
        print(result.stderr.decode('utf8', errors='replace'), file=sys.stderr)
        raise ValueError('建置失敗，請查看啟動視窗的錯誤訊息。')
    if signature(ROOT, SOURCES) != before:
        raise ValueError('建置期間來源有變更，請重新建置。')
    if not description(DIST)['count'] or any((DIST / p).stat().st_size == 0 for p in FILES):
        raise ValueError('輸出不完整，請先檢查正式電台及來源檔。')
    manifest.write_text(json.dumps(dict(source=before, package=signature(DIST, FILES))), encoding='utf8')


def devices():
    """Only consider mounted Windows removable volumes labelled Kindle."""
    if os.name != 'nt':
        return []
    kernel = ctypes.windll.kernel32
    volumes = []
    for letter in string.ascii_uppercase:
        root = Path(letter + ':/')
        if kernel.GetDriveTypeW(str(root)) != 2:  # DRIVE_REMOVABLE
            continue
        label = ctypes.create_unicode_buffer(261)
        serial = ctypes.c_ulong()
        if kernel.GetVolumeInformationW(str(root), label, len(label), ctypes.byref(serial),
                                        None, None, None, 0) and label.value.casefold() == 'kindle':
            volumes.append((root, serial.value))
    return volumes


def check_layout(root):
    for name in ['meishan', 'system', 'system/version.txt', *installed(root)]:
        path = root / name
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('裝置檔案為連結，停止更新。')
        if name not in ('meishan', 'system') and not stat.S_ISREG(info.st_mode):
            raise ValueError('實機檔案格式不符。')
    if (root / 'system/version.txt').read_text(encoding='utf8').strip() != FIRMWARE:
        raise ValueError('不是已驗證的 Kindle Touch 5.3.7.3，無法更新。')
    if (b'id="com.meishan.clock"' not in (root / 'meishan/config.xml').read_bytes()
            or b'APP_ID="com.meishan.clock"' not in (root / 'emergency.sh').read_bytes()):
        raise ValueError('未找到相符的日曆電台程式，無法覆寫。')


def blocked(root):
    if any(p.suffix.lower() == '.bin' for p in root.iterdir()):
        return '根目錄有 .bin 更新檔。請先用 Kindle 選單完成更新，切勿手動重啟。'
    if (root / 'meishan/restart').exists():
        return '已有待重啟的更新，請完成上一次更新後再操作。'
    return ''


def status(drives=None):
    result = dict(app='kindle-maintenance', ready=False, device=None, token=None,
                  preview=(DIST / 'meishan/index.html').is_file(), reason='')
    if result['preview']:
        try:
            result['local'] = description(DIST)
            saved = json.loads((DIST / 'build.json').read_text(encoding='utf8'))
            result['ready'] = (saved['source'] == signature(ROOT, SOURCES)
                               and saved['package'] == signature(DIST, FILES))
        except (OSError, KeyError, ValueError, TypeError):
            pass
    if drives is None:
        drives = devices()
    if not drives:
        result['reason'] = '未連接 USB 儲存裝置。預覽與建置仍可使用。'
    elif len(drives) != 1:
        result['reason'] = '偵測到多台 Kindle，請只連接要更新的那一台。'
    else:
        root, serial = drives[0]
        try:
            check_layout(root)
            result['device'] = dict(drive=root.drive, firmware=FIRMWARE, **description(root))
            result['reason'] = blocked(root)
            if result['ready'] and not result['reason']:
                key = f"{root}:{serial}:{signature(root, installed(root))}:{saved['package']}"
                result['token'] = hashlib.sha256(key.encode()).hexdigest()
        except ValueError as exc:
            result['reason'] = str(exc)
        except OSError:
            result['reason'] = '請確認 Kindle 已掛載，且日曆電台檔案完整。'
    return result


def copy_verified(src, dst):
    shutil.copyfile(src, dst)
    if digest(src) != digest(dst):
        raise OSError('檔案驗證失敗')


@contextmanager
def staging_area(root, serial):
    if (root, serial) not in devices() or blocked(root):
        raise ValueError('裝置已變更。')
    stage = Path(tempfile.mkdtemp(dir=root / 'meishan', prefix='.upload-'))
    try:
        yield stage
    finally:
        if (root, serial) in devices() and stage.resolve().parent == root / 'meishan':
            for name in FILES:
                (stage / Path(name).name).unlink(missing_ok=True)
            stage.rmdir()


def deploy(token):
    drives = devices()
    state = status(drives)
    if not state['token'] or state['token'] != token:
        raise ValueError(state['reason'] or '裝置或建置內容已變更，請重新檢查後確認。')
    root, serial = drives[0]
    needed = sum((DIST / name).stat().st_size for name in FILES)
    if shutil.disk_usage(root).free < needed + 1024 * 1024:
        raise ValueError('Kindle 可用空間不足。')
    backup = BACKUPS / dt.datetime.now().strftime('K5-update-%Y%m%d-%H%M%S-%f')
    (backup / 'meishan').mkdir(parents=True)
    hashes = []
    before = installed(root)
    for name in before:
        copy_verified(root / name, backup / name)
        hashes.append(f'{digest(backup / name)}  {name}')
    (backup / 'SHA256.txt').write_text('\n'.join(hashes) + '\n', encoding='utf8')
    # Keep staging on the target volume so each replace is atomic. Only the
    # allowlisted app files are replaced. Logs, localStorage and books stay put.
    changed = []
    try:
        with staging_area(root, serial) as stage:
            for name in FILES:
                copy_verified(DIST / name, stage / Path(name).name)
            if status()['token'] != token or installed(root) != before or signature(root, before) != signature(backup, before):
                raise ValueError('裝置或程式在備份時已變更，已取消。')
            for name in FILES:
                (stage / Path(name).name).replace(root / name)
                changed.append(name)
            if signature(root, FILES) != signature(DIST, FILES) or blocked(root):
                raise ValueError('上傳驗證失敗或裝置有其他更新。')
        if (root, serial) not in devices() or blocked(root):
            raise ValueError('裝置或更新狀態已變更。')
        (root / 'meishan/restart').touch(exist_ok=False)
    except (OSError, ValueError) as exc:
        if not changed:
            raise ValueError(f'上傳取消，未替換檔案。備份位於 {backup}') from exc
        try:
            check_layout(root)
            if (root, serial) not in devices():
                raise OSError('裝置已離線')
            for name in reversed(changed):
                if name in before:
                    copy_verified(backup / name, root / name)
                else:
                    (root / name).unlink(missing_ok=True)
        except (OSError, ValueError):
            raise ValueError(f'無法完整復原，請勿重啟。請檢查備份 {backup}') from exc
        raise ValueError(f'上傳失敗，已還原原始檔案。備份位於 {backup}') from exc
    return str(backup)
