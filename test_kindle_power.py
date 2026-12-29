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
