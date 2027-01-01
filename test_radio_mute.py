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
total=20 station=7 stamp=10 want=play level=19 volume=19 DUMP=ok engine="" timer="" until="" reported="" resume=""
UPTIME=/proc/uptime
log_memory() { :; }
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
        # Not as an argument: Git Bash cuts those off after 8 KB.
        subprocess.run([bash, '-s'], input=script.encode(), check=True)

    def test_failed_streams_do_not_block_commands(self):
        source = Path(__file__).with_name('kindle_app').joinpath('radio.sh').read_text(encoding='utf8')
        loop = source[source.index('ticks=$((ticks + 1))'):]
        script = r"""
set -eu
GSTLOG=/dev/null station=17 want=play ticks=0 silent=0 fails=0 reconnect=0
player_pid=123 source_pid=456 heard="" state=connecting
url='https://jt.ximalaya.com/episode.m4a?channel=rss'
report() { state=$1; }
go_idle() { want=stop; }
stop_player() { player_pid=""; source_pid=""; }
log() { :; }
sounding() { return 1; }
kill() { [ "$2" = 456 ] || [ "$mode" = silent ]; }
wait() { exit 31; }
start_player() { [ "$mode" = live ] || exit 32; }
case "$mode" in
    stalled) heard=1 reconnect=1 ;;
    live) url=http://example.invalid/live reconnect=1 ;;
esac
while [ "$want" = play ] && [ "$ticks" -lt 21 ]; do
""" + loop + r"""
[ "$state" = failed ]
case "$mode" in
    silent) [ "$ticks" = 20 ] ;;
    live) [ "$ticks" = 3 ] ;;
    *) [ "$ticks" = 1 ] ;;
esac
"""
        for mode in ('failed', 'silent', 'stalled', 'live'):
            with self.subTest(mode=mode):
                subprocess.run([bash, '-s'], input=('mode=' + mode + '\n' + script).encode(), check=True, timeout=8)
