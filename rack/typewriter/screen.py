"""Take screen.png from the built Kindle app, with sample battery and Wi-Fi values.

Run build_kindle_app.py first, then: python screen.py [folder of the built app]
Needs Microsoft Edge and Pillow.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
app = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1]/'dist/meishan'
edge = next(p for p in (Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'),
                        Path('C:/Program Files/Microsoft/Edge/Application/msedge.exe')) if p.exists())
sample = '''<script>readWifi=readBattery=function(){};setInterval(function(){var t=+new Date()/1000;
wifiStatus(3,t);battery(85,0,t,60,12)},200)</script></html>'''
html = (app/'index.html').read_text(encoding='utf-8')
assert html.rstrip().endswith('</html>')
out = HERE/'screen.png'
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
    page, frame, shot = Path(tmp)/'app.html', Path(tmp)/'frame.html', Path(tmp)/'shot.png'
    page.write_text(html.rstrip()[:-len('</html>')]+sample, encoding='utf-8')
    frame.write_text('<body style="margin:0"><iframe src="app.html" style="border:0;width:600px;height:800px">')
    subprocess.run([str(edge), '--headless=new', '--disable-gpu', '--hide-scrollbars', '--window-size=800,1000',
                    '--force-device-scale-factor=1', '--virtual-time-budget=9000', f'--user-data-dir={tmp}/profile',
                    f'--screenshot={shot}', frame.as_uri()], check=True, timeout=60, capture_output=True)
    with Image.open(shot) as image:
        image.crop((0, 0, 600, 800)).convert('L').save(out)
