"""Typewriter dock for Kindle Touch and e-Power QI10000. Units: mm.

Two parts: body (keys, Kindle slot, rear charging dock) and roller.
X = width, Y = front to back, Z = up. Device positions match stable117.
Sizes and fit clearances live in params.toml.
Adapted from "Typewriter Kindle & E-Reader Stand" by Artem Novichkov
(printables.com/model/1886726), CC BY-NC-SA 4.0. Remodelled here, without the
original files. Same license; see ATTRIBUTION.txt.
"""
import json
import os
import tomllib
from pathlib import Path
import build123d as b
from math import radians, sin, cos, tan, hypot
try:
    from cad import model
except ImportError:                          # the packaged program has no cad command
    def model(f): return f

P = tomllib.loads((Path(__file__).parent/'params.toml').read_text(encoding='utf-8'))
for name, value in json.loads(os.environ.get('DOCK_SET', '{}')).items():   # used by gui.py
    part, field = name.split('.')
    P[part][field] = float(value)
OUT = Path(os.environ.get('DOCK_OUT', '.'))
K, BANK, CABLE = P['kindle'], P['bank'], P['cable']
LOCK = P['roller']['gap']
GROW = P['print']['expansion']               # allowance per side for printed pockets

LEAN = radians(K['tilt'])
T = tan(LEAN)
GAP = K['thickness'] + 2*(K['face_gap']+GROW)
BANK_W = BANK['width'] + 2*(BANK['side_gap']+GROW)
BANK_D = BANK['depth'] + 2*(BANK['face_gap']+GROW)
SLOT_W = K['width'] + 2*(K['side_gap']+GROW)
FLOOR = 5
SLOT_Z = FLOOR + CABLE['room']               # rear edge of the slot floor
SLOT_Y = 18.0                                # front edge of the slot floor
BACK_Y = SLOT_Y + GAP*cos(LEAN)
WIDTH = SLOT_W + 19
LIP = SLOT_Z + GAP*sin(LEAN) + K['slot_depth'] # front deck
TOP = LIP + 28                               # rear cowl
COWL = 18                                    # cowl radius
ROLL_R, ROLL_Z = 8.5, LIP + 4.2
SLIDE = 14                                   # travel of the roller lock
RAILS = (-SLOT_W/2+5.5, SLOT_W/2-32.5)       # left ends of the 12 mm rails
KEYS = min(11.6, (WIDTH-22)/10)              # key pitch
LOW = (b.Align.CENTER, b.Align.CENTER, b.Align.MIN)
PLUG_Y = min(SLOT_Y-1.5, BACK_Y-(K['thickness']/2+5)*cos(LEAN)-10*sin(LEAN)-.6)
WINDOW = 26 if K['home_button'] else 0


def front_y(z): return BACK_Y - GAP/cos(LEAN) + (z-SLOT_Z)*T
def back_y(z): return BACK_Y + (z-SLOT_Z)*T
ROLL_Y = front_y(ROLL_Z) - (ROLL_R+.6)/cos(LEAN)
FRONT = -56
COWL_Y = back_y(TOP) + 7 + COWL
BANK_Y = COWL_Y + 9 + BANK_D/2 # centre of the power bank
REAR = BANK_Y + BANK_D/2 + 20
assert KEYS >= 10 and RAILS[1] > 22, 'Kindle too narrow for this layout'
assert BANK['width'] < WIDTH-20, 'power bank too wide'


def deck_z(y): return 11 + (y-FRONT)*(LIP-11)/(0-FRONT)


def yz(points, x0, x1):
    s = b.extrude(b.Plane.YZ*b.Polygon(*points, align=None), amount=x1-x0, dir=(1, 0, 0))
    return b.Pos(x0, 0, 0)*s


def xz(points, y0, y1):
    s = b.extrude(b.Plane.XZ*b.Polygon(*points, align=None), amount=y1-y0, dir=(0, 1, 0))
    return b.Pos(0, y0, 0)*s


def block(x, y, z, w, d, h, r):
    s = b.Box(w, d, h, align=LOW)
    return b.Pos(x, y, z)*b.fillet(s.edges().filter_by(b.Axis.Z), r)


def rod(x0, x1, y, z, r):
    return b.Pos((x0+x1)/2, y, z)*b.Cylinder(r, x1-x0, rotation=(0, 90, 0))


def rail(x0, x1, grow=0.0, z0=0.0):
    """Dovetail on the deck. The roller groove uses the same shape, grown."""
    n, w, h = 2.6+grow, 4.3+grow, 2.4+grow
    y = ROLL_Y
    return yz([(y-n, LIP-z0), (y-n, LIP), (y-w, LIP+h), (y+w, LIP+h), (y+n, LIP), (y+n, LIP-z0)], x0, x1)


def key(x, y, letter):
    """Round key; the 45 degree cone below the cap prints without support."""
    top = deck_z(y)+6.2
    s = b.Pos(x, y, top-1.8)*b.Cylinder(4.7, 1.8, align=LOW)
    s = b.chamfer(s.edges().group_by(b.Axis.Z)[-1], .4)
    s += b.Pos(x, y, top-4.2)*b.Cone(2.3, 4.7, 2.4, align=LOW)
    s += b.Pos(x, y, top-10)*b.Cylinder(2.3, 5.8, align=LOW)
    if letter:
        t = b.Text(letter, 5.6, font='Arial', font_style=b.FontStyle.BOLD, align=(b.Align.CENTER, b.Align.CENTER))
        s -= b.Pos(x, y, top-.6)*b.extrude(t, amount=2)
    return s


def keys():
    out = []
    for y, row in ((-8.5, 'QWERTYUIOP'), (-20.5, ' ASDFGHJKL '), (-32.5, ' ZXCVBNM ')):
        for i, c in enumerate(row):
            out.append(key((i-(len(row)-1)/2)*KEYS, y, c.strip()))
    y = -45
    top = deck_z(y)+6.2
    out.append(b.Pos(0, y, top-1.8)*b.extrude(b.SlotOverall(60, 7.4), amount=1.8))
    out.append(b.Pos(0, y, top-1.8)*b.extrude(b.SlotOverall(60, 7.4), amount=-2.4, taper=45))
    out.append(b.Pos(0, y, top-4.2)*b.extrude(b.SlotOverall(55.2, 2.6), amount=-5))
    return out


def body():
    base = block(0, (FRONT+REAR)/2, 0, WIDTH, REAR-FRONT, 5, 12)
    base = b.fillet(base.edges().group_by(b.Axis.Z)[-1], 1)
    # Housing: key slope, flat deck, Kindle rest and rounded rear cowl.
    r = COWL
    pts = [(FRONT, 0), (FRONT, 11), (0, LIP), (back_y(LIP), LIP), (back_y(TOP), TOP), (COWL_Y-r, TOP)]
    lines = [b.Line(p, q) for p, q in zip(pts, pts[1:])]
    lines += [b.ThreePointArc(pts[-1], (COWL_Y-r+r*sin(radians(45)), TOP-r+r*cos(radians(45))), (COWL_Y, TOP-r)),
              b.Line((COWL_Y, TOP-r), (COWL_Y, 0)), b.Line((COWL_Y, 0), pts[0])]
    house = b.extrude(b.Plane.YZ*b.make_face(b.Wire(lines)), amount=WIDTH/2, both=True)
    house &= block(0, (FRONT+COWL_Y)/2, -1, WIDTH, COWL_Y-FRONT, 80, 6)
    # Kindle slot, square to the 12 degree lean, with a lead-in on the front edge.
    slot = b.Box(SLOT_W, GAP, 120, align=(b.Align.CENTER, b.Align.MAX, b.Align.MIN))
    house -= b.Pos(0, BACK_Y, SLOT_Z)*b.Rot(-K['tilt'], 0, 0)*slot
    s = base+house
    for k in keys():
        s += k
    for x in RAILS:
        s += rail(x, x+12, z0=1)
    # Plug room under the Kindle, arch through the cowl, floor slot for the cable.
    c = CABLE['width']/2
    shoulder = SLOT_Z-2
    s -= xz([(-c, FLOOR), (c, FLOOR), (c, shoulder), (0, shoulder+c), (-c, shoulder)], PLUG_Y, COWL_Y+5)
    s -= block(0, (SLOT_Y+BANK_Y-10)/2, -1, 24, BANK_Y-10-SLOT_Y+2, 8, 5)
    # Rear charging dock: two corner cradles around the power bank.
    w, d = BANK_W, BANK_D
    c = min(26, w/2-8.5)                     # keep the cable opening free
    for side in (-1, 1):
        cheek = block(side*(w/2+4-c/2), BANK_Y, 4, c, d+8, FLOOR-4+BANK['grip'], 4)
        cheek -= block(side*(w/2-15), BANK_Y, 3, 30, d, BANK['grip']+3, 1)
        s += b.fillet(cheek.edges().group_by(b.Axis.Z)[-1], 1.5)
    for x in (14-WIDTH/2, WIDTH/2-14):                      # 12 x 2 mm adhesive feet
        for y in (FRONT+14, REAR-14):
            s -= b.Pos(x, y, 0)*b.Cylinder(6.2, 2)
    s.color = '#40777b'
    return s


def roller():
    """Modelled in its locked position; its flat side lies on the deck."""
    y, z, e = ROLL_Y, ROLL_Z, WIDTH/2
    s = rod(-SLOT_W/2-1.5, SLOT_W/2+1.5, y, z, ROLL_R)
    for a in (-1, 1):
        for x0, x1, r in ((e-8.3, e, 8.9), (e-7.4, e-6.2, 9.4), (e-2.2, e-1, 9.4)):
            s += rod(*sorted((a*x0, a*x1)), y, z, r)
    # Return lever.
    path = [(4-e, y), (-e-6, y-4), (-e-10, y-22)]
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        n = hypot(x1-x0, y1-y0)
        px, py = 2.2*(y1-y0)/n, -2.2*(x1-x0)/n
        q = b.Polygon((x0+px, y0+py), (x1+px, y1+py), (x1-px, y1-py), (x0-px, y0-py), align=None)
        s += b.Pos(0, 0, LIP)*b.extrude(q, amount=4.5)
    s += b.Pos(-e-6, y-4, LIP)*b.Cylinder(2.2, 4.5, align=LOW)
    s += b.Pos(-e-10, y-25, LIP)*b.Cylinder(4.6, 5.2, align=LOW)
    s &= b.Pos(0, 0, LIP)*b.Box(400, 200, 40, align=LOW)
    if WINDOW:                               # finger window for the home button
        s -= b.Pos(0, y, LIP+3.3+WINDOW)*b.Cylinder(WINDOW, 40, rotation=(90, 0, 0))
    # Lock: drop on 14 mm to the left, then push right onto the dovetails.
    for x in RAILS:
        s -= rail(x-.2, x+12+SLIDE+.6, grow=LOCK, z0=.01)
        s -= b.Pos(x+12.6+SLIDE/2, y, LIP-1)*b.Box(SLIDE, 8.6+4*LOCK, 3.4+2*LOCK, align=LOW)
    s.color = '#22262b'
    return s


def fit_test(p, r):
    """Thin gauges with the real clearances: Kindle slot, bank pocket, roller lock."""
    out = []
    # The second gauge of each pair is 0.5 mm wider and has a notch in one end.
    for w, d, y in ((SLOT_W, GAP, 0), (SLOT_W, GAP+.5, -20), (BANK_W, BANK_D, 32), (BANK_W, BANK_D+.5, 90)):
        out.append(b.Pos(0, y, 0)*(b.Box(w+6, d+6, 6, align=LOW) - b.Box(w, d, 20)))
    out[1] -= b.Pos(SLOT_W/2+3, -20, 3)*b.Box(3, 4, 20, align=LOW)
    out[3] -= b.Pos(BANK_W/2+3, 90, 3)*b.Box(3, 4, 20, align=LOW)
    x = RAILS[0]+13.5
    cut = b.Pos(x, ROLL_Y, LIP-3)*b.Box(32, 15, 30, align=LOW)
    out.append(b.Pos(-20-x, 62-ROLL_Y, 3-LIP)*(p & cut))
    out.append(b.Pos(20-x, 62-ROLL_Y, -LIP)*(r & cut))
    return b.Compound(children=[b.Part(o.wrapped) for o in out])


@model
def typewriter_dock():
    return b.Compound(children=[body(), roller()])


def clash(a, c):
    r = a & c
    return 0 if r is None else round(sum(x.volume for x in r.solids()), 2)


if __name__ == '__main__':
    p, r = body(), roller()
    for n, o in (('body', p), ('roller', r)):
        print(n, 'valid', o.is_valid, 'solids', len(o.solids()), [round(v, 1) for v in o.bounding_box().size],
              'cm3', round(o.volume/1000, 1))
    lean = b.Pos(0, BACK_Y, SLOT_Z)*b.Rot(-K['tilt'], 0, 0)
    kw, kh, kt = K['width'], K['height'], K['thickness']
    device = b.Box(kw, kt, kh, align=LOW)
    device = b.fillet(device.edges().group_by(b.Axis.Z)[0].filter_by(b.Axis.X), min(4, kt/2-.2))  # rounded lower edge, estimated
    back, front = -kt/2, min(-kt/2, kt/2-GAP)
    things = dict(
        kindle_back=lean*b.Pos(0, back-.01, .01)*device,
        kindle_front=lean*b.Pos(0, front+.01, .01)*device,
        plug=lean*b.Pos(0, back+2.5, -5.5)*b.Box(12, 15, 9),
        bank=b.Pos(0, BANK_Y, FLOOR+.01)*b.Box(BANK['width'], BANK['depth'], BANK['height'], align=LOW),
        screen=lean*b.Pos(0, -60, K['screen_bottom'])*b.Box(kw-26, 99, 120, align=LOW))
    if WINDOW:
        things['home_button'] = lean*b.Pos(0, -30, K['home_button'])*b.Box(18, 38, 5)
    hits = {n: (clash(p, o), clash(r, o)) for n, o in things.items()}
    for n, (in_body, in_roller) in hits.items():
        print('clash', n, 'body', in_body, 'roller', in_roller)
    print('clash locked', clash(p, r), 'dropped in', clash(p, b.Pos(-SLIDE, 0, 0)*r),
          'halfway', clash(p, b.Pos(-SLIDE/2, 0, 0)*r))
    print('lift when locked', clash(p, b.Pos(0, 0, 1)*r), 'lift when dropped in', clash(p, b.Pos(-SLIDE, 0, 1)*r))
    (OUT/'layout.json').write_text(json.dumps(dict(P, back_y=BACK_Y, slot_z=SLOT_Z, bank_y=BANK_Y, lip=LIP, slot=GAP, pocket=BANK_D,
        slot_w=SLOT_W, pocket_w=BANK_W, clash=hits,
        size=[round(v, 1) for v in p.bounding_box().size])))
    print(f'slot {SLOT_W:.1f} x {GAP:.1f}, tilt {K["tilt"]}, bank pocket {BANK_W:.1f} x '
          f'{BANK_D:.1f}, bank y {BANK_Y:.2f}, kindle at y {BACK_Y:.3f} z {SLOT_Z}, deck {LIP:.2f}, slot depth at front {LIP-SLOT_Z-GAP*sin(LEAN):.2f}')
    b.export_stl(p, str(OUT/'Kindle-typewriter-body.stl'), tolerance=.03, angular_tolerance=.15)
    b.export_stl(b.Pos(0, 0, -LIP)*r, str(OUT/'Kindle-typewriter-roller.stl'), tolerance=.03, angular_tolerance=.15)
    b.export_stl(fit_test(p, r), str(OUT/'Kindle-typewriter-fit-test.stl'), tolerance=.03, angular_tolerance=.15)
