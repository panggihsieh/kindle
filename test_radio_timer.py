import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

git_bash = Path('C:/Program Files/Git/bin/bash.exe')
bash = str(git_bash) if git_bash.is_file() else shutil.which('bash')

# clock is weekday (0 Sunday) and HHMM, up is the uptime in seconds.
SETUP = r"""
set -u
total=20 station=0 stamp=0 want=stop level=0 volume=55 DUMP=ok engine="" running=no
SPEAKER=/dev/null timer="" until="" worked="" manual="" checked="" resume="" reported="" alarms="" ringing="" sound="" fails=0
log() { :; }
log_memory() { :; }
stop_player() { running=no; }
start_player() { running=yes; }
set_speaker() { :; }
report() { reported="$1,${station},${stamp}"; }
read_value() { :; }
date() { case "$1" in +%w%H%M) echo "$clock" ;; *) echo "${clock#?}" ;; esac; }
at() { clock="$1$2"; checked="$2"; }
up() { echo "$1.25 99.10" > "$UPTIME"; }
is() { [ "${reported%%,*} $want $running" = "$1" ] || { echo "line $2: ${reported%%,*} $want $running, not $1"; exit 1; }; }
up 1000
"""


@unittest.skipUnless(bash, 'requires bash')
class RadioTimerTests(unittest.TestCase):
    def run_script(self, body):
        source = Path(__file__).with_name('kindle_app').joinpath('radio.sh').read_text(encoding='utf8')
        functions = source[source.index('go_idle()'):source.index('# ---- Main loop')]
        functions = 'set_volume() { level="$1"; }\n' + functions
        with tempfile.TemporaryDirectory() as folder:
            uptime = Path(folder, 'uptime').as_posix()
            # The stubs come last, so they replace read_value from the script.
            result = subprocess.run([bash, '-s'], input=(f'UPTIME="{uptime}"\n' + functions + SETUP + body).encode(),
                                    capture_output=True, timeout=30)
        self.assertEqual((result.returncode, (result.stdout + result.stderr).decode()), (0, ''))

    def test_work_hours(self):
        self.run_script(r"""
for t in 10800 11159 11330 11659 50800 51000; do clock=$t; work_time || { echo "$t closed"; exit 1; }; done
for t in 10759 11200 11329 11700 12359 60900 00900; do clock=$t; ! work_time || { echo "$t open"; exit 1; }; done
""")

    def test_radio_waits_for_work_hours_and_goes_on(self):
        self.run_script(r"""
at 1 0730; handle play,3,55,10,work;  is "waiting wait no" $LINENO
at 1 0759; check_timer;               is "waiting wait no" $LINENO
at 1 0800; check_timer;               is "connecting play yes" $LINENO
report playing
at 1 1159; check_timer;               is "playing play yes" $LINENO
at 1 1200; check_timer;               is "waiting wait no" $LINENO
handle play,3,40,10,work;             is "waiting wait no" $LINENO
at 1 1330; check_timer;               is "connecting play yes" $LINENO
[ "$level" = 40 ] || exit 2
at 5 1700; check_timer;               is "waiting wait no" $LINENO
at 6 0900; check_timer;               is "waiting wait no" $LINENO
at 1 0800; check_timer;               is "connecting play yes" $LINENO
at 1 1200; check_timer; handle stop,3,55,11; is "stopped stop no" $LINENO
at 1 1330; check_timer;               is "stopped stop no" $LINENO
""")

    def test_station_chosen_by_hand_plays_outside_work_hours(self):
        self.run_script(r"""
at 1 1900; handle play,3,55,10,work;  is "waiting wait no" $LINENO
handle play,4,55,11,work,now;         is "connecting play yes" $LINENO
report playing
at 1 1901; check_timer;               is "playing play yes" $LINENO
# Volume, another station, a failed station and an alarm keep it playing.
handle play,4,40,11,work; check_timer; is "playing play yes" $LINENO
handle play,5,40,12,work;             is "connecting play yes" $LINENO
go_idle; report failed
handle play,6,40,13,work;             is "connecting play yes" $LINENO
resume=1; ring birds 60 alarm; end_ring; is "connecting play yes" $LINENO
# Once work hours begin, their end counts again.
at 2 0800; check_timer;               is "connecting play yes" $LINENO
at 2 1200; check_timer;               is "waiting wait no" $LINENO
# The same when chosen in the last minute of work hours.
at 2 1659; handle play,3,55,14,work,now; is "connecting play yes" $LINENO
at 2 1700; check_timer;               is "waiting wait no" $LINENO
# After a stop, the play button waits; so does setting the timer while playing.
handle play,3,55,15,work,now; handle stop,3,55,16
handle play,3,55,17,work;             is "waiting wait no" $LINENO
handle play,3,55,18;                  is "connecting play yes" $LINENO
handle play,3,55,18,work; check_timer; is "waiting wait no" $LINENO
""")

    def test_alarm_does_not_end_the_wait(self):
        self.run_script(r"""
alarms=2b,70,0630b0,0700b0,2200b0
at 2 1200; handle play,3,55,10,work;  is "waiting wait no" $LINENO
clock=21300; checked=1259; check_alarms
[ "$want$resume" = ring1 ] || exit 2
end_ring;                             is "waiting wait no" $LINENO
clock=30800; checked=0759; check_alarms; check_timer
[ "$want$resume" = ring1 ] || exit 3
end_ring;                             is "connecting play yes" $LINENO
""")

    def test_stops_after_the_chosen_hours(self):
        self.run_script(r"""
for hours in 1 2 3 4; do
    up 1000; handle "play,3,55,$hours,$hours"; report playing
    up $((999 + hours * 3600)); check_timer;  is "playing play yes" $LINENO
    up $((1000 + hours * 3600)); check_timer; is "stopped stop no" $LINENO
    # The page may not know yet that the radio has stopped.
    handle "play,3,40,$hours,$hours";         is "stopped stop no" $LINENO
done
up 90000; handle play,3,55,9,1;       is "connecting play yes" $LINENO
up 93599; check_timer;                is "connecting play yes" $LINENO
up 93600; check_timer;                is "stopped stop no" $LINENO
""")

    def test_time_left_survives_other_stations_and_volume(self):
        self.run_script(r"""
handle play,3,55,10,1; report playing
up 2000; handle play,3,40,10,1; handle play,4,40,11,1; report playing
up 3000; resume=1; ring birds 60 alarm; handle play,4,30,11,1; end_ring
go_idle; report failed
up 4000; handle play,5,30,12,1; report playing
up 4599; check_timer;                 is "playing play yes" $LINENO
up 4600; check_timer;                 is "stopped stop no" $LINENO
# Stopping by hand begins a new listening time.
up 5000; handle play,3,55,13,1
up 6000; handle stop,3,55,14; handle play,3,55,15,1
up 9599; check_timer;                 is "connecting play yes" $LINENO
up 9600; check_timer;                 is "stopped stop no" $LINENO
""")

    def test_changing_the_timer_while_playing(self):
        self.run_script(r"""
at 6 1000
handle play,3,55,10; report playing;  is "playing play yes" $LINENO
up 99999; check_timer;                is "playing play yes" $LINENO
up 1000; handle play,3,55,10,1
up 2000; handle play,3,55,10,2
up 9199; check_timer;                 is "playing play yes" $LINENO
handle play,3,55,10
up 9200; check_timer;                 is "playing play yes" $LINENO
handle play,3,55,10,work; check_timer; is "waiting wait no" $LINENO
handle play,3,55,11,junk;             is "connecting play yes" $LINENO
[ -z "$timer" ] || exit 2
""")


if __name__ == '__main__':
    unittest.main()
