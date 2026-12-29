"""Exercise the Kindle idle/restart loop with a fake clock and fake LIPC."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

GIT_BASH = Path('C:/Program Files/Git/bin/bash.exe')
BASH = str(GIT_BASH) if GIT_BASH.is_file() else shutil.which('bash')
SCRIPT = Path(__file__).parent / 'kindle_app/restart_watch.sh'

STUBS = r"""
set -u
dir="$PWD"
set -- "$dir" "$1" "$2"
period=30
[ "$3" != updates ] || period=5
step=0
seconds=1000
foreground=com.meishan.clock
power=active
inhibited=0
date() { echo "$seconds"; }
lipc-get-prop() {
    case "$2" in
        state) echo "$power";;
        activeApp) echo "$foreground";;
        preventScreenSaver) echo "$inhibited";;
        *) exit 41;;
    esac
}
lipc-set-prop() {
    echo "$step $*"
    case "$3" in
        preventScreenSaver) inhibited="$4";;
    esac
}
sync() { echo "$step sync"; }
reboot() { echo "$step reboot"; exit 0; }
sleep() {
    [ "$1" = "$period" ] || exit 42
    step=$((step+1))
    seconds=$((seconds+period))
    case "$step" in
    SCENARIO
    *) exit 0;;
    esac
}
"""


@unittest.skipUnless(BASH, 'requires Bash')
class WatchTests(unittest.TestCase):
    def simulate(self, steps, enabled=1, worker="power", stale=False):
        scenario = '\n'.join(f'{i}) {step};;' for i, step in enumerate(steps, 1))
        script = SCRIPT.read_text(encoding='utf8').replace('/tmp/meishan-restart.pid', '${dir}/test.pid')
        script = script.replace('/tmp/meishan-power.pid', '${dir}/power.pid')
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'index.html').touch()
            if stale:
                Path(tmp, 'restart').touch()
            result = subprocess.run([BASH, '-s', '--', str(enabled), worker], cwd=tmp,
                                    input=STUBS.replace('SCENARIO', scenario)+script,
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout

    def test_renew_and_release_only_our_inhibit(self):
        events = self.simulate([':', ':', 'inhibited=0', 'foreground=com.lab126.booklet.home'])
        self.assertEqual(events.count('preventScreenSaver 1'), 2)
        self.assertEqual(events.count('touchScreenSaverTimeout 1'), 3)
        self.assertIn('4 com.lab126.powerd -i preventScreenSaver 0', events)
        self.assertNotIn(' start ', events)
        events = self.simulate(['inhibited=1', 'foreground=com.lab126.settings'])
        self.assertNotIn('preventScreenSaver', events)

    def test_twenty_minutes_idle_in_foreground(self):
        events = self.simulate([':'] * 40)
        self.assertEqual(events.count('touchScreenSaverTimeout 1'), 40)
        self.assertEqual(events.count('preventScreenSaver 1'), 1)
        self.assertNotIn(' start ', events)

    def test_resume_once_after_screensaver_or_suspended_loop(self):
        for steps in ([':', 'power=screenSaver', 'power=active; foreground=com.lab126.booklet.home', ':'],
                      [':', 'seconds=$((seconds+900)); foreground=com.lab126.home', ':']):
            events = self.simulate(steps)
            self.assertEqual(events.count('start app://com.meishan.clock'), 1)
            self.assertEqual(events.count('touchScreenSaverTimeout'), 1)

    def test_settings_and_reading_are_not_interrupted(self):
        for other in ('com.lab126.settings', 'com.lab126.booklet.reader'):
            events = self.simulate([':', 'power=screenSaver', 'power=active; foreground='+other,
                                    'foreground=com.lab126.booklet.home'])
            self.assertNotIn(' start ', events)
            self.assertEqual(events.count('touchScreenSaverTimeout'), 1)

    def test_multiple_usb_intervals_and_no_reboot_on_plain_return(self):
        for ticks in (1, 4, 12):
            steps = ['mv "$dir/index.html" "$dir/offline"'] + [':'] * ticks
            steps += ['mv "$dir/offline" "$dir/index.html"', 'touch "$dir/restart"']
            events = self.simulate(steps, worker='updates')
            self.assertEqual(events.splitlines(), [f'{len(steps)} sync', f'{len(steps)} reboot'])

    def test_boot_consumes_stale_marker_without_reboot(self):
        events = self.simulate(['cat "$dir/restart.log"', ':'], worker='updates', stale=True)
        self.assertIn('cleared boot marker', events)
        self.assertNotIn('reboot', events)

    def test_failed_reboot_is_logged_and_not_repeated(self):
        events = self.simulate(['reboot(){ echo failed; return 1; }; touch "$dir/restart"',
                                'cat "$dir/restart.log"', ':'], worker='updates')
        self.assertEqual(events.count('failed'), 1)
        self.assertIn('reboot returned rc=1', events)

    def test_usb_update_takes_priority_and_keep_awake_can_be_disabled(self):
        events = self.simulate([':', 'mv "$dir/index.html" "$dir/offline"',
                                'mv "$dir/offline" "$dir/index.html"; touch "$dir/restart"'], worker='updates')
        self.assertIn('3 reboot', events)
        self.assertEqual(events.count('touchScreenSaverTimeout'), 0)
        self.assertEqual(self.simulate([':', ':'], enabled=0), '')
        self.assertIn('2 reboot', self.simulate([':', 'touch "$dir/restart"'], enabled=0, worker='updates'))

PAGE_STUBS = r"""
set -u
dir="$PWD"
set -- "$dir" 1 page
clock=0 foreground=com.meishan.clock power=active launch=works pids="" next=100
date() { if [ "${1:-}" = +%s ]; then echo $((5000+clock)); else echo "t=$clock"; fi; }
sync() { :; }
dmesg() { echo "kernel line"; }
pidof() { echo "$pids"; }
page() { next=$((next+1)); pids="$pids $next"; mkdir "$dir/proc/$next"; printf '%s\0' "$@" > "$dir/proc/$next/cmdline"; }
open() { foreground=com.meishan.clock; page /usr/bin/mesquite -l com.meishan.clock -c /mnt/us/meishan/; }
die() { rm -r "$dir/proc/$next"; pids=""; echo "syslog t=$clock" >> "$dir/messages"; }
home() { foreground=com.lab126.booklet.home; }
lipc_get_prop() { if [ "$2" = state ]; then echo "$power"; else echo "$foreground"; fi; }
lipc_set_prop() {
    echo "$clock $3"
    case "$launch,$3" in
        *,*booklet.home) home; [ "$launch" != through_home ] || launch=works ;;
        works,*) open ;;
    esac
}
sleep() {
    count="$1"
    while [ "$count" -gt 0 ]; do
        count=$((count-1)) clock=$((clock+1))
        case "$clock" in
        SCENARIO
        esac
    done
}
mkdir "$dir/proc"; printf 'MemTotal: 1 kB\nMemFree: 77 kB\n' > "$dir/proc/meminfo"; echo "older line" > "$dir/messages"
"""


@unittest.skipUnless(BASH, 'requires Bash')
class PageTests(unittest.TestCase):
    """The clock's page process ends: keep the system log, reopen only a dead clock."""
    START = 'app://com.meishan.clock'

    def simulate(self, events, until=60, before='open'):
        scenario = '\n'.join(f'{at}) {action};;' for at, action in events.items())
        script = SCRIPT.read_text(encoding='utf8').replace('lipc-', 'lipc_').replace('-prop', '_prop')
        for old, new in (('/tmp/meishan-page', '${dir}/kept'), ('PROC=/proc', 'PROC="$dir/proc"'),
                         ('/var/log/messages', '"$dir/messages"')):
            self.assertIn(old, script)
            script = script.replace(old, new)
        stubs = PAGE_STUBS.replace('SCENARIO', f'{scenario}\n{until}) exit 0;;')
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'index.html').touch()
            result = subprocess.run([BASH, '-s'], cwd=tmp, input=(stubs + before + '\n' + script).encode(),
                                    capture_output=True, timeout=60)
            self.assertEqual((result.returncode, result.stderr), (0, b''))
            self.logs = {p.name: p.read_text(encoding='utf8') for p in Path(tmp).glob('page*.log')}
            starts = [line.split() for line in result.stdout.decode().splitlines()]
            return [(int(at), app) for at, app in starts]

    def test_dead_clock_is_logged_then_reopened_once(self):
        for death in ('die', ': > "$dir/proc/$next/cmdline"; echo "syslog t=$clock" >> "$dir/messages"'):
            starts = self.simulate({20: death}, until=200)
            self.assertEqual([app for _, app in starts], [self.START])
            self.assertLessEqual(starts[0][0], 32)
            self.assertIn('syslog t=20', self.logs['page-crash.1.log'])
            self.assertIn('kernel line', self.logs['page-crash.1.log'])
            self.assertIn('MemFree: 77 kB', self.logs['page-crash.1.log'])
            self.assertNotIn('MemTotal', self.logs['page-crash.1.log'])
            self.assertIn('front=com.meishan.clock', self.logs['page.log'])
            self.assertIn('clock is back as 102', self.logs['page.log'])
            self.assertNotIn('page-closed.log', self.logs)

    def test_leaving_the_clock_never_reopens_it(self):
        for leave in ('home', 'foreground=com.lab126.booklet.reader', 'foreground=com.lab126.booklet.settings',
                      'power=screenSaver'):
            self.assertEqual(self.simulate({19: leave, 20: 'die'}, until=200), [])
            self.assertIn('not reopened', self.logs['page.log'])
            self.assertIn('syslog t=20', self.logs['page-closed.log'])
            self.assertNotIn('page-crash.1.log', self.logs)

    def test_both_front_apps_are_logged_when_home_appears_after_the_page_ended(self):
        self.assertEqual(self.simulate({20: 'die', 23: 'home'}, until=200), [])
        self.assertIn('front=com.meishan.clock power=active memory=; now front=com.lab126.booklet.home',
                      self.logs['page.log'])

    def test_usb_drive_mode_is_left_alone(self):
        offline = 'mv "$dir/index.html" "$dir/offline"'
        online = 'mv "$dir/offline" "$dir/index.html"'
        self.assertEqual(self.simulate({20: 'die', 21: offline, 100: 'home; ' + online}, until=200), [])
        self.assertEqual(set(self.logs), {'page.log'})
        self.assertEqual([line.split(' ', 1)[1] for line in self.logs['page.log'].splitlines()],
                         ['watch started', 'watching page process 101'])
        # Back on the clock's screen, but its page did not survive drive mode.
        starts = self.simulate({20: 'die', 21: offline, 100: online}, until=200)
        self.assertEqual(len(starts), 1)
        self.assertGreater(starts[0][0], 100)

    def test_goes_through_home_when_starting_does_nothing(self):
        starts = self.simulate({20: 'launch=through_home; die'}, until=200)
        self.assertEqual([app for _, app in starts], [self.START, 'app://com.lab126.booklet.home', self.START])
        self.assertIn('clock is back', self.logs['page.log'])
        # The user opened a book while the first try was running.
        starts = self.simulate({20: 'launch=broken; die', 33: 'foreground=com.lab126.booklet.reader'}, until=200)
        self.assertEqual(len(starts), 1)
        self.assertIn('clock is not back, front=com.lab126.booklet.reader', self.logs['page.log'])

    def test_at_most_three_times_an_hour_and_three_logs(self):
        crashes = {at: 'die' for at in (20, 120, 220, 320, 420)}
        crashes[400] = 'open'
        starts = self.simulate(crashes, until=1500)
        self.assertEqual(len(starts), 3)
        self.assertEqual(sum(name.startswith('page-crash') for name in self.logs), 3)
        self.assertIn('syslog t=420', self.logs['page-crash.1.log'])
        self.assertEqual(self.logs['page.log'].count('waiting'), 2)
        crashes = {at: 'die' for at in (20, 120, 220, 320)}
        crashes[400] = 'clock=3600'
        starts = self.simulate(crashes, until=3700)
        self.assertEqual(len(starts), 4)
        self.assertGreaterEqual(starts[3][0] - starts[0][0], 3600)

    def test_system_reopening_and_other_pages_are_not_touched(self):
        self.assertEqual(self.simulate({20: 'die', 22: 'open'}, until=200), [])
        self.assertIn('opened it again as 102', self.logs['page.log'])
        # The browser is not the clock, and an unknown process is never acted on.
        browser = 'page /usr/bin/mesquite -l com.lab126.browser'
        self.assertEqual(self.simulate({20: 'die'}, until=200, before=browser), [])
        self.assertNotIn('watching', self.logs['page.log'])
        self.assertEqual(len(self.simulate({20: 'die; ' + browser}, until=60)), 1)

    def test_only_options_the_kindle_tools_support(self):
        # BusyBox 1.17.1 on the Kindle has no grep -E and no head -c.
        for script in SCRIPT.parent.glob('*.sh'):
            self.assertNotRegex(script.read_text(encoding='utf8'), r'grep -[a-zA-Z]*E|head -c')

    def test_started_at_boot(self):
        boot = SCRIPT.with_name('emergency.sh').read_text(encoding='utf8')
        self.assertIn('for worker in updates power page; do', boot)


@unittest.skipUnless(BASH, 'requires Bash')
class WifiReturnTests(unittest.TestCase):
    def test_return_only_after_requested_settings(self):
        source = SCRIPT.with_name('radio.sh').read_text(encoding='utf8')
        functions = source[source.index('wifi_return=off'):source.index('wifi_last=')]
        stub = r"""
set -u
APP_DIR=.
power=active
sqlite3(){ echo com.lab126.booklet.settings; }
lipc-get-prop(){ if [ "$2" = state ]; then echo "$power"; else echo "$foreground"; fi; }
lipc-set-prop(){ echo "$3"; }
visit(){ foreground="$1"; check_wifi_return; }
settings(){ visit com.lab126.booklet.settings; }
home(){ visit com.lab126.booklet.home; }
"""
        cases = [
            ('open_wifi; visit com.meishan.clock; settings; settings; home; home', 1),
            ('open_wifi; home; visit com.lab126.settings; visit com.lab126.home; home', 1),
            ('settings; home', 0),
            ('open_wifi; home; home', 0),
            ('open_wifi; settings; visit com.lab126.booklet.reader; home', 0),
            ('open_wifi; settings; visit com.meishan.clock; home', 0),
            ('open_wifi; settings; power=screenSaver; home; power=active; home', 0),
            ('open_wifi; for i in {1..12}; do home; done; settings; home', 0),
            ('open_wifi; settings; APP_DIR=missing; home; APP_DIR=.; home', 0),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'index.html').touch()
            for scenario, count in cases:
                with self.subTest(scenario=scenario):
                    result = subprocess.run([BASH, '-s'], cwd=tmp, input=stub+functions+scenario+'\nexit 0\n',
                                            text=True, capture_output=True, timeout=10)
                    self.assertEqual(result.stderr, '')
                    self.assertEqual(result.stdout.count('app://com.meishan.clock'), count)
