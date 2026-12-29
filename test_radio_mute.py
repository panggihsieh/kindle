import unittest
from pathlib import Path
import subprocess
import shutil

git_bash = Path('C:/Program Files/Git/bin/bash.exe')
bash = str(git_bash) if git_bash.is_file() else shutil.which('bash')


@unittest.skipUnless(bash, 'requires bash')
class RadioMuteTests(unittest.TestCase):
    def test_mute_restore_and_alarm(self):
        source = Path(__file__).with_name('kindle_app').joinpath('radio.sh').read_text(encoding='utf8')
        functions = source[source.index('set_volume()'):source.index('# ---- Main loop')]
        script = functions + r"""
set -eu
total=20 station=7 stamp=10 want=play level=19 volume=19 DUMP=ok
stop_player() { running=no; }
start_player() { running=yes; }
set_speaker() { [ "$1" -gt 0 ] || exit 30; }
report() { state=$1; }
handle play,7,0,10
[ "$state:$running:$level" = muted:no:0 ]
handle play,7,19,10
[ "$state:$running:$level" = connecting:yes:19 ]
handle play,7,0,10
handle play,8,0,11
[ "$state:$station:$running" = muted:8:no ]
resume=1
ring birds 60 alarm
handle play,8,15,11
[ "$level" = 60 ]
end_ring
[ "$state:$level:$running" = connecting:15:yes ]
"""
        subprocess.run([bash, '-c', script], check=True)
