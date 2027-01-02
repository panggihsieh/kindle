import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

git_bash = Path('C:/Program Files/Git/bin/bash.exe')
bash = str(git_bash) if git_bash.is_file() else shutil.which('bash')

# Runs the real main loop on a clock of its own. "up" is the uptime, which begins at 1000;
# the scenario sets the time of day with "start HHMM" and acts at chosen uptimes.
STUBS = r"""
front=com.meishan.clock power=1 linked=1 link_delay=5 link_at=0 airplane="" works=1
radio_cmd="" wifi_cmd="" page_fetched=1 now=1000 day=1
start() { offset=$(( (10#$1 / 100) * 3600 + (10#$1 % 100) * 60 - now )); }
exec 3>&1                                  # the script hides the output of its commands
event() { echo "$now $*" >&3; }
sleep() {
    now=$((now + $1))
    scenario
    echo "$now.00 1.00" > "$UPTIME"
}
skip() { now=$1; }
press() { radio_cmd="$1"; }
date() {
    local s=$(( (now + offset) % 86400 )) t
    printf -v t '%02d%02d' $((s / 3600)) $((s % 3600 / 60))
    case "$1" in
        +%S) printf '%02d\n' $((s % 60)) ;;
        +%w) echo "$day" ;;
        +%w%H%M) echo "$day$t" ;;
        +%H%M) echo "$t" ;;
        *) echo "$now" ;;
    esac
}
lipc_set_prop() {
    case "$2" in
        wirelessEnable) event "wifi $3"; power="$3" link_at=$((now + link_delay)) ;;
        *) event "$2 $3" ;;
    esac
}
lipc_get_prop() {
    case "$2" in
        activeApp) echo "$front" ;;
        wirelessEnable) echo "$power" ;;
        cmState) if [ "$power$works" = 11 ] && [ "$now" -ge "$link_at" ]; then echo CONNECTED; else echo NA; fi ;;
    esac
}
sqlite3() {
    case "$2" in
        *mswifi*msradio*) echo "$wifi_cmd|$page_fetched|$radio_cmd" ;;
        *msalarm*) echo "$alarm_set" ;;
        *msfetched*) echo "$page_fetched" ;;
        *) : ;;
    esac
}
alarm_set="0b,70,0630b0,0700b0,2200b0"
wifi_status() { bars=3; [ "$power" = 1 ] || bars="${ghost:--1}"; }
start_player() { stop_player; event "player ${want}"; player_pid=$$ ticks=0 heard="" silent=0; }
stop_player() { player_pid="" pending="" title=""; }
sounding() { return 0; }
log() { :; }
log_memory() { :; }
pick_dump() { :; }
set_speaker() { :; }
DUMP=ok total=20 mute=""
"""


@unittest.skipUnless(bash, 'requires bash')
class RadioWifiTests(unittest.TestCase):
    def simulate(self, setup, events, until, mark=False, save=1):
        source = Path(__file__).with_name('kindle_app').joinpath('radio.sh').read_text(encoding='utf8')
        source = source.replace('lipc-', 'lipc_').replace('-prop', '_prop')
        begin, main = source.index('want="stop" station=0'), source.index('# ---- Main loop')
        loop = source[source.index('wifi_return=off\n'):]
        cases = '\n'.join(f'[ "$now" -lt {at} ] || [ -n "${{done{at}:-}}" ] || {{ done{at}=1; {action}; }}'
                          for at, action in events.items())
        script = f'''
APP_DIR=. DB=db TMP=. UPTIME=uptime WIFI_MARK=mark SAVE_WIFI={save} GSTLOG=gst STAT=stat SPEAKER=/dev/null engine=""
echo "1000.00 1.00" > uptime
{source[begin:main]}
{STUBS}
scenario() {{ :
{cases}
[ "$now" -lt {until} ] || exit 0
}}
{setup}
{loop}'''
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'index.html').touch()
            if mark:
                Path(tmp, 'mark').touch()
            result = subprocess.run([bash, '-s'], cwd=tmp, input=script.encode(), capture_output=True, timeout=120)
            self.marked = Path(tmp, 'mark').exists()
            self.radio = Path(tmp, 'radio.js').read_text() if Path(tmp, 'radio.js').exists() else ''
        self.assertEqual((result.returncode, result.stderr.decode()), (0, ''))
        out = [line.split(' ', 1) for line in result.stdout.decode().splitlines()]
        return [(int(at), what) for at, what in out]

    def names(self, events):
        return [what for _, what in events]

    def test_sleeps_when_idle_and_wakes_for_the_radio(self):
        events = self.simulate('start 1000', {1020: 'page_fetched=2', 1100: 'press play,3,55,10'}, 1130)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'player play'])
        self.assertLess(events[0][0], 1040)                      # soon after the first forecast
        self.assertLessEqual(events[1][0], 1104)
        self.assertLessEqual(events[2][0] - events[1][0], 8)     # only after it is connected
        self.assertFalse(self.marked)

    def test_stays_on_while_playing_and_for_two_minutes_after(self):
        events = self.simulate('start 1000; radio_cmd=""', {
            1010: 'press play,3,55,10', 1020: 'page_fetched=2; skip 9000', 9010: 'press stop,3,55,11'}, 9200)
        self.assertEqual(self.names(events), ['player play', 'wifi 0'])
        self.assertTrue(9130 <= events[1][0] <= 9150, events)
        self.assertTrue(self.marked)

    def test_work_hours_come_first(self):
        events = self.simulate('start 0700', {
            1010: 'press play,3,55,10,work', 1020: 'page_fetched=2',
            1050: 'skip $((1000 + 57 * 60))'}, 1000 + 62 * 60)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'player play'])
        self.assertTrue(1000 + 58 * 60 <= events[1][0] <= 1000 + 58 * 60 + 5, events)   # 07:58
        self.assertTrue(1000 + 60 * 60 <= events[2][0] <= 1000 + 60 * 60 + 5, events)   # 08:00
        # The lunch break: off two minutes after 12:00, back before 13:30.
        events = self.simulate('start 1159', {
            1010: 'press play,3,55,10,work', 1020: 'page_fetched=2',
            1200: 'weather_at=99999; skip $((1000 + 88 * 60))'}, 1000 + 92 * 60)
        self.assertEqual(self.names(events), ['player play', 'wifi 0', 'wifi 1', 'player play'])
        self.assertTrue(1000 + 91 * 60 <= events[3][0] <= 1000 + 91 * 60 + 5, events)

    def test_station_chosen_outside_work_hours_wakes_it(self):
        events = self.simulate('start 1900', {
            1010: 'press play,3,55,10,work', 1020: 'page_fetched=2', 1100: 'press play,4,55,11,work,now'}, 1400)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'player play'])
        self.assertLessEqual(events[2][0], 1112)

    def test_no_early_connection_on_weekends(self):
        events = self.simulate('start 0700; day=6', {
            1010: 'press play,3,55,10,work', 1020: 'page_fetched=2',
            1050: 'skip $((1000 + 57 * 60))'}, 1000 + 59 * 60)
        self.assertEqual(self.names(events), ['wifi 0'])

    def test_hour_timer_keeps_wifi_until_it_stops(self):
        events = self.simulate('start 1000', {
            1010: 'press play,3,55,10,1', 1020: 'page_fetched=2; skip 4590'}, 4760)
        self.assertEqual(self.names(events), ['player play', 'wifi 0'])
        self.assertTrue(4730 <= events[1][0] <= 4750, events)
        self.assertIn('stopped', self.radio)

    def test_hourly_weather(self):
        events = self.simulate('start 1000', {
            1020: 'page_fetched=2', 1050: 'skip 4600', 4660: 'page_fetched=3', 4700: 'skip 8250'}, 8480)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'wifi 0', 'wifi 1', 'wifi 0'])
        self.assertLessEqual(events[2][0], 4675)
        # The forecast did not come: give up after three minutes.
        self.assertTrue(180 <= events[4][0] - events[3][0] <= 195, events)

    def test_alarm_rings_without_wifi(self):
        events = self.simulate('start 0620; alarm_set=0b,70,0630b1,0700b0,2200b0', {
            1020: 'page_fetched=2', 1050: 'skip 1590'}, 1620)
        self.assertEqual(self.names(events), ['wifi 0', 'player ring'])
        self.assertTrue(1600 <= events[1][0] <= 1603, events)

    def test_other_apps_and_airplane_mode_are_respected(self):
        events = self.simulate('start 1000', {
            1020: 'page_fetched=2', 1060: 'front=com.lab126.booklet.reader'}, 1400)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1'])
        self.assertEqual(self.simulate('start 1000; power=0', {1020: 'page_fetched=2'}, 1400), [])
        self.assertEqual(self.simulate('start 1000; works=0', {1020: 'page_fetched=2'}, 1400), [])
        self.assertEqual(self.simulate('start 1000', {1020: 'page_fetched=2'}, 1400, save=0), [])

    def test_wifi_settings_wake_it(self):
        events = self.simulate('start 1000', {
            1020: 'page_fetched=2', 1060: 'wifi_cmd=5'}, 1070)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'start app://com.lab126.booklet.home'])

    def test_wifi_that_does_not_come_back_is_switched_again(self):
        events = self.simulate('start 1000', {
            1020: 'page_fetched=2', 1100: 'press play,3,55,10; works=0', 1136: 'works=1'}, 1150)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'wifi 0', 'wifi 1', 'player play'])
        # Without any network the player still gets its try and reports the failure.
        events = self.simulate('start 1000', {
            1020: 'page_fetched=2', 1100: 'press play,3,55,10; works=0'}, 1175)
        self.assertEqual(events[-1][1], 'player play')

    def test_wifi_that_returns_by_itself_is_switched_off_again(self):
        events = self.simulate('start 1000; ghost=2', {1020: 'page_fetched=2'}, 1080)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 0'])

    def test_switched_on_after_a_restart(self):
        events = self.simulate('start 1000', {}, 1020, mark=True)
        self.assertEqual(self.names(events), ['wifi 1'])
        self.assertFalse(self.marked)

    def test_volume_and_stop_while_connecting(self):
        events = self.simulate('start 1000; link_delay=12', {
            1020: 'page_fetched=2', 1100: 'press play,3,55,10', 1106: 'press play,3,40,10'}, 1130)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1', 'player play'])
        events = self.simulate('start 1000; link_delay=12', {
            1020: 'page_fetched=2', 1100: 'press play,3,55,10', 1106: 'press stop,3,55,11'}, 1130)
        self.assertEqual(self.names(events), ['wifi 0', 'wifi 1'])


if __name__ == '__main__':
    unittest.main()
