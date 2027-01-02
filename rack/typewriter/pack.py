"""Package the CAD page as a Windows program, in dist/typewriter-cad (git-ignored).

Needs an environment with: pip install build123d pyinstaller
build123d 0.14.0 stops on computers that have a font without a name. In _get_font_faces of its
text.py, add before the line with Font_SystemFont(...):  if not font_name: return fonts
"""
import importlib.metadata
import shutil
from pathlib import Path

import PyInstaller.__main__

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/'dist'/'typewriter-cad'
NAME = 'Kindle-Typewriter-CAD'
DATA = ['dock.py', 'pen_cup.py', 'params.toml', 'gui.html', 'devices.json', 'screen.png', 'render.py', 'player.js', 'ATTRIBUTION.txt', 'three']

args = [str(HERE/'gui.py'), '--name', NAME, '--onedir', '--console', '--noconfirm',
        '--distpath', str(OUT), '--workpath', str(OUT/'work'), '--specpath', str(OUT/'work')]
for name in DATA:
    args += ['--add-data', f'{HERE/name};{name if (HERE/name).is_dir() else "."}']
args += ['--add-data', f"{HERE.parents[1]/'dist'/'meishan'};app"]       # run build_kindle_app.py first
for package in ('build123d', 'nanocct', 'ocpsvg', 'ocp_gordon', 'lib3mf', 'bd_materials'):
    args += ['--collect-all', package]
PyInstaller.__main__.run(args)

app = OUT/NAME
shutil.copy(HERE/'ATTRIBUTION.txt', app)
shutil.copy(HERE.parents[1]/'LICENSE', app)
# Licence texts of the packaged libraries.
notes = app/'licenses'
notes.mkdir(exist_ok=True)
shutil.copy(HERE/'three'/'LICENSE', notes/'three.js.txt')
for d in importlib.metadata.distributions():
    for f in d.files or []:
        if any(w in f.name.upper() for w in ('LICENSE', 'LICENCE', 'COPYING', 'NOTICE')) and f.suffix not in ('.py', '.pyc'):
            source = Path(d.locate_file(f))
            if source.is_file():
                shutil.copy(source, notes/f'{d.name}-{f.name}')
print(shutil.make_archive(str(OUT/NAME), 'zip', OUT, NAME))
