import subprocess
import tempfile
import unittest
from pathlib import Path

from test_radio_mute import bash


@unittest.skipUnless(bash, 'requires bash')
class BatteryTests(unittest.TestCase):
    def estimate(self, steps, pace0='', pace1=''):
        """Runs (uptime, level, charging, radio) steps; returns the hours (off, on) after each."""
        source = Path(__file__).with_name('kindle_app').joinpath('battery.sh').read_text(encoding='utf8')
        functions = source[source.index('estimate()'):source.index('read_rate()')]
        script = (f'set -eu\nbefore="" radio_before="" drops="" saved="" pace0="{pace0}" pace1="{pace1}"\n'
                  'RATE=/dev/null UPTIME=/dev/stdin\n' + functions)
        for up, level, charging, radio in steps:
            script += (f'level={level} charging={charging} radio={radio}\nestimate <<< "{up}.10 5.00"\n'
                       'echo "$(hours "$pace0") $(hours "$pace1")"\n')
        result = subprocess.run([bash, '-c', script], check=True, capture_output=True, text=True, timeout=30)
        return [tuple(map(int, line.split())) for line in result.stdout.splitlines()]

    def test_steady_use_gives_hours_after_three_percent(self):
        steps = [(1500 * i, 40 - i, 0, 1) for i in range(6)]
        self.assertEqual(self.estimate(steps), [(-1, -1)] * 4 + [(-1, 15), (-1, 14)])

    def test_radio_on_and_off_are_measured_apart(self):
        steps = [(1500 * i, 90 - i, 0, 1) for i in range(5)]
        steps += [(6000 + 4500 * i, 86 - i, 0, 0) for i in range(1, 6)]
        self.assertEqual(self.estimate(steps)[-1], (81 * 4500 // 3600, 81 * 1500 // 3600))

    def test_saved_paces_show_at_once(self):
        self.assertEqual(self.estimate([(60, 38, 0, 0)], '4500', '1555'), [(47, 16)])

    def test_charging_starts_anew_and_keeps_the_paces(self):
        steps = [(100, 40, 0, 0), (400, 41, 1, 0), (9000, 60, 0, 0), (9300, 59, 0, 0), (9600, 58, 0, 0)]
        self.assertEqual(self.estimate(steps, '3600')[-1], (58, -1))

    def test_follows_a_change_of_use(self):
        steps, up = [], 0
        for i in range(17):
            steps.append((up, 80 - i, 0, 0))
            up += 1500 if i < 8 else 4500
        self.assertEqual(self.estimate(steps)[-1][0], 64 * 4500 // 3600)

    def test_long_stay_on_one_level_raises_the_estimate(self):
        steps = [(1500 * i, 40 - i, 0, 0) for i in range(5)] + [(15000, 36, 0, 0)]
        first, later = self.estimate(steps)[-2:]
        self.assertGreater(later[0], first[0])

    def test_whole_script_reads_radio_state_and_saved_paces(self):
        source = Path(__file__).with_name('kindle_app').joinpath('battery.sh').read_text(encoding='utf8')
        body = source[source.index('# Measures the pace'):].replace('sleep "${POLL}"', 'exit 0')
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder)
            (app / 'index.html').write_text('x')
            (app / 'radio.js').write_text("radioStatus('playing',6,1);")
            (app / 'battery.rate').write_text('4500,1555\n')
            script = ('APP_DIR=. OUT=battery.js RATE=battery.rate UPTIME=/proc/uptime POLL=1 REFRESH=3600\n'
                      'read_level() { level=38 charging=0; }\n' + body)
            subprocess.run([bash, '-c', script], check=True, cwd=folder, timeout=30)
            self.assertRegex((app / 'battery.js').read_text(), r'^battery\(38,0,\d+,47,16\);')


if __name__ == '__main__':
    unittest.main()
