"""Typewriter dock for Kindle Touch and e-Power QI10000. Units: mm.

v3, the official version, has three parts: reader (keys and Kindle slot), charger
(rear battery dock) and roller. Two upright dovetails join the first two: the
charger drops onto the reader from above and lifts off again.
body() is v1, the reader and the charger in one piece. All parts are solid and
print without support.
X = width, Y = front to back, Z = up. Device positions match stable117.
Sizes and fit clearances live in params.toml.
Adapted from "Typewriter Kindle & E-Reader Stand" by Artem Novichkov
(printables.com/model/1886726), CC BY-NC-SA 4.0. Remodelled here, without the
original files. Same license; see ATTRIBUTION.txt.
"""
import json
import os
import tomllib
from functools import cache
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
    P[part][field] = value if isinstance(value, str) else float(value)
OUT = Path(os.environ.get('DOCK_OUT', '.'))
K, BANK, CABLE = P['kindle'], P['bank'], P['cable']
PORT, JOINT = P['port'], P['joint']
GROW = P['print']['expansion']               # allowance per side for printed pockets
LOCK = P['roller']['gap'] + GROW             # per side, with the roller flush
WEDGE = P['roller']['taper']                 # the rails widen by this per mm, on each side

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
SPARE = 2.5                                  # room to push the roller past flush
FLANK = 1.7/2.4                              # undercut of the rails per mm of height
RAILS = (-SLOT_W/2+5.5, SLOT_W/2-32.5)       # left ends of the 12 mm rails
KEYS = min(11.6, (WIDTH-22)/10)              # key pitch
RISE = radians(48)                           # slope of hidden overhangs, prints without support
NECK, TAIL, DEEP = 4.0, 6.5, 5.0             # dovetails of the v3 joint: half widths and depth
SEAM = JOINT['gap'] + 2*GROW                 # per side: both halves of the joint are printed
LOW = (b.Align.CENTER, b.Align.CENTER, b.Align.MIN)
PLUG_Y = min(SLOT_Y-1.5, BACK_Y-(K['thickness']/2+5)*cos(LEAN)-10*sin(LEAN)-.6)
WINDOW = 26 if K['home_button'] else 0


def front_y(z): return BACK_Y - GAP/cos(LEAN) + (z-SLOT_Z)*T
def back_y(z): return BACK_Y + (z-SLOT_Z)*T
ROLL_Y = front_y(ROLL_Z) - (ROLL_R+.6)/cos(LEAN)
FRONT = -56
COWL_Y = back_y(TOP) + 7 + COWL
BANK_Y = COWL_Y + 9 + BANK_D/2               # centre of the power bank
REAR = BANK_Y + BANK_D/2 + 20
JOINT_X = max(BANK_W/2-3.6, CABLE['width']/2+9.2)          # in line with the battery dock, clear of the cable opening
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


def wedge(profile, x0, x1):
    """Right half (y, z) of a rail section at x0, extruded so that both flanks spread by WEDGE."""
    half = b.Plane.YZ*b.Polygon((-1.7, profile[0][1]), *profile, (-1.7, profile[-1][1]), align=None)
    half = b.Pos(x0, 0, 0)*b.extrude(half, amount=(x1-x0)*hypot(1, WEDGE), dir=(1, WEDGE, 0))
    return b.Pos(0, ROLL_Y, LIP)*(half+b.mirror(half, about=b.Plane.XZ))


def rail(x):
    """Wedge-shaped dovetail on the deck, narrow end left. Pushing the roller right
    clamps it: the wedge stops it sideways, the undercut pulls it down onto the deck."""
    n = 2.6-6*WEDGE
    return wedge([(n, -1), (n, 0), (n+FLANK*2.4, 2.4)], x, x+12)


def groove(x):
    """Same flanks in the roller, LOCK wider. The mouth is cut back for the spread of the
    first layer and the roof is higher than the rail, so that only the flanks touch."""
    x0 = x-SPARE
    n = 2.6-6*WEDGE+LOCK-SPARE*WEDGE
    return wedge([(n+.35, -.01), (n+.35, .35/FLANK), (n+FLANK*2.8, 2.8)], x0, x+13)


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


def port(grow=0.0):
    """Side view of the opening for the Type-C plug: straight sides, and a roof that prints without support."""
    w, tip = min(PORT['width'], BANK_D-3)/2, 3                    # tip: half of the short bridge at the top
    z = FLOOR+PORT['height']
    top = z+(w-tip)*tan(RISE)
    low = FLOOR if not grow else FLOOR-1                          # the rim is rooted in the base
    k = grow*tan(RISE/2)                                          # offsets the slope by the same amount
    side = [(w+grow, low), (w+grow, z+k), (tip+k, top+grow)]
    if top > FLOOR+BANK['grip']-4:                                # too little wall left above: open to the top
        side = [(w+grow, low), (w+grow, FLOOR+BANK['grip']+1)]
    return [(BANK_Y+y, h) for y, h in side]+[(BANK_Y-y, h) for y, h in side[::-1]]


def port_side(s):
    """Opening in the right side of the battery dock, with a thicker rim."""
    wall = BANK_W/2+4                                             # outer side of the battery dock
    zone = b.Pos(0, BANK_Y, 0)*b.Box(400, BANK_D+8, FLOOR+BANK['grip']-1.5, align=LOW)
    s += yz(port(2.4), wall-.5, wall+PORT['rim']) & zone
    return s-yz(port(), BANK_W/2-1, wall+PORT['rim']+1)


@cache                                       # shared by the one-piece and the two-part body
def housing():
    """Keys, Kindle slot and the whole base plate, without the battery dock."""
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
        s += rail(x)
    # Plug room under the Kindle, arch through the cowl, floor slot for the cable.
    c = CABLE['width']/2
    shoulder = SLOT_Z-2
    s -= xz([(-c, FLOOR), (c, FLOOR), (c, shoulder), (0, shoulder+c), (-c, shoulder)], PLUG_Y, COWL_Y+5)
    s -= block(0, (SLOT_Y+BANK_Y-10)/2, -1, 24, BANK_Y-10-SLOT_Y+2, 8, 5)
    return s


def cradles(s, post=None):
    """Rear charging dock: two corner cradles around the power bank, each with an optional post towards the Kindle."""
    w, d = BANK_W, BANK_D
    c = min(26, w/2-8.5)                     # keep the cable opening free
    for side in (-1, 1):
        cheek = block(side*(w/2+4-c/2), BANK_Y, 4, c, d+8, FLOOR-4+BANK['grip'], 4)
        cheek -= block(side*(w/2-15), BANK_Y, 3, 30, d, BANK['grip']+3, 1)
        s += b.fillet(cheek.edges().group_by(b.Axis.Z)[-1], 1.5)
        if post:
            y = BANK_Y-d/2-2
            s += b.Pos(side*JOINT_X, (post+y)/2, 4)*b.Box(15.2, y-post, FLOOR-4+BANK['grip']-2, align=LOW)
    return port_side(s)


def feet(s, *rows):
    for x in (14-WIDTH/2, WIDTH/2-14):                      # 12 x 2 mm adhesive feet
        for y in rows:
            s -= b.Pos(x, y, 0)*b.Cylinder(6.2, 2)
    s.color = '#40777b'
    return s


def body():
    """v1: one piece."""
    return feet(cradles(housing()), FRONT+14, REAR-14)


def dovetail(x, grow=0.0):
    """Upright rail on the charger, or its groove in the reader (grown). The lower end slopes, so that
    the rail prints without support and the charger hangs on it when the reader is picked up."""
    y, lean = COWL_Y, (TAIL-NECK)/DEEP
    k = grow*hypot(1, lean)                                       # sideways, for a gap of grow square to the flanks
    top = TOP+1 if grow else min(TOP-COWL, FLOOR+BANK['grip']-2)
    n, w, d = NECK+k, TAIL+k+grow*lean, DEEP+grow
    root = .01 if grow else SEAM+1
    s = b.extrude(b.Polygon((-n, y+root), (-n, y), (-w, y-d), (w, y-d), (n, y), (n, y+root), align=None), amount=top)
    if not grow:                                                  # printed corners are never sharp
        s = b.fillet(s.edges().filter_by(b.Axis.Z).group_by(b.Axis.Y)[0], .8)
    z, t = FLOOR-(.4 if grow else 0), tan(RISE)
    return b.Pos(x, 0, 0)*(s & yz([(y+2, z-2*t), (y-9, z+9*t), (y-9, top+20), (y+2, top+20)], -20, 20))


def reader():
    """v3, front part: keys and Kindle slot, with two grooves in the back."""
    s = housing() & b.Pos(0, COWL_Y, -5)*b.Box(400, 400, 200, align=(b.Align.CENTER, b.Align.MAX, b.Align.MIN))
    for x in (-JOINT_X, JOINT_X):
        s -= dovetail(x, SEAM)
    return feet(s, FRONT+14, COWL_Y-8)


def charger():
    """v3, rear part: battery dock with two rails."""
    face = COWL_Y+SEAM
    s = housing() & b.Pos(0, face, -5)*b.Box(400, 400, 200, align=(b.Align.CENTER, b.Align.MIN, b.Align.MIN))
    s = cradles(s, face)
    for x in (-JOINT_X, JOINT_X):
        s += dovetail(x)
    return feet(s, face+8, REAR-14)


def joint_test(f, c):
    """The lower 18 mm of one rail and its groove, with the real clearances."""
    cut = b.Pos(JOINT_X, COWL_Y, 2)*b.Box(18, 16, 18, align=LOW)
    return b.Compound(children=[b.Part((b.Pos(x-JOINT_X, -COWL_Y, -2)*(o & cut)).wrapped) for x, o in ((-12, f), (12, c))])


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
    # Lock: drop on 14 mm to the left, then push right until the dovetails clamp.
    wide = 2*(4.3+6*WEDGE+LOCK+.3)
    for x in RAILS:
        s -= groove(x)
        s -= b.Pos(x+12.6+SLIDE/2, y, LIP-1)*b.Box(SLIDE, wide, 3.8, align=LOW)
    s.color = '#22262b'
    return s


def gauge(w, d):
    """Both ends of a w x d pocket on a flat strip. The side on the print bed is 0.5 mm wider
    front to back: a device that stops at the step needs a little more clearance."""
    wall, arm, wide, h = 2.4, min(14, w/3), 1.6, 4
    s = b.Box(w+2*wall, d+2*wall, h, align=LOW)-b.Box(w-2*arm, 2*d, 3*h)
    s -= b.Box(w, d, 3*h)+b.Box(w, d+.5, 2*wide)
    return s+b.Pos(0, d/2+3.1, 0)*b.Box(w+2*wall, 5, .8, align=LOW)


def fit_test(p, r):
    """Small gauges with the real clearances: Kindle slot, bank pocket, roller lock."""
    y1 = GAP/2+BANK_D/2+12
    y2 = y1+BANK_D/2+17
    out = [gauge(SLOT_W, GAP), b.Pos(0, y1, 0)*gauge(BANK_W, BANK_D)]
    # One rail and its groove. Both pieces end flush when the fit is right.
    x, cut = RAILS[0]+5, b.Box(18, 15, 8, align=LOW)
    out.append(b.Pos(-12-x, y2-ROLL_Y, 2-LIP)*(p & b.Pos(x, ROLL_Y, LIP-2)*cut))
    out.append(b.Pos(12-x, y2-ROLL_Y, -LIP)*(r & b.Pos(x, ROLL_Y, LIP-2)*cut))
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
    # Type-C plug in the side of the power bank, upright or flat, 6.5 to 17 mm above its lower end.
    things['type_c'] = b.Pos(BANK['width']/2+15, BANK_Y, FLOOR+.3)*b.Box(30, min(12.4, BANK_D-4), PORT['height']-.3, align=LOW)
    if WINDOW:
        things['home_button'] = lean*b.Pos(0, -30, K['home_button'])*b.Box(18, 38, 5)
    hits = {n: (clash(p, o), clash(r, o)) for n, o in things.items()}
    for n, (in_body, in_roller) in hits.items():
        print('clash', n, 'body', in_body, 'roller', in_roller)
    print('clash locked', clash(p, r), 'dropped in', clash(p, b.Pos(-SLIDE, 0, 0)*r),
          'halfway', clash(p, b.Pos(-SLIDE/2, 0, 0)*r))
    print('lift when locked', clash(p, b.Pos(0, 0, 1)*r), 'lift when dropped in', clash(p, b.Pos(-SLIDE, 0, 1)*r))
    (OUT/'layout.json').write_text(json.dumps(dict(P, back_y=BACK_Y, slot_z=SLOT_Z, bank_y=BANK_Y, bank_z=FLOOR, lip=LIP, slot=GAP, pocket=BANK_D,
        slot_w=SLOT_W, pocket_w=BANK_W, clash=hits,
        size=[round(v, 1) for v in p.bounding_box().size])))
    print(f'slot {SLOT_W:.1f} x {GAP:.1f}, tilt {K["tilt"]}, bank pocket {BANK_W:.1f} x '
          f'{BANK_D:.1f}, bank y {BANK_Y:.2f}, kindle at y {BACK_Y:.3f} z {SLOT_Z}, deck {LIP:.2f}, slot depth at front {LIP-SLOT_Z-GAP*sin(LEAN):.2f}')
    b.export_stl(p, str(OUT/'Kindle-typewriter-body.stl'), tolerance=.03, angular_tolerance=.15)
    b.export_stl(b.Pos(0, 0, -LIP)*r, str(OUT/'Kindle-typewriter-roller.stl'), tolerance=.03, angular_tolerance=.15)
    # v3: the same checks for the two-part body, and the joint itself.
    f, c = reader(), charger()
    for n, o in (('v3 reader', f), ('v3 charger', c)):
        print(n, 'valid', o.is_valid, 'solids', len(o.solids()), [round(v, 1) for v in o.bounding_box().size], 'cm3', round(o.volume/1000, 1))
    print('v3 clash', {n: round(clash(f, o)+clash(c, o), 2) for n, o in things.items()}, 'roller', clash(f, r))
    print('v3 joint: together', clash(f, c), 'lifting', [clash(f, b.Pos(0, 0, z)*c) for z in (1, 10, 30, 50)],
          'pulled back 1 mm', clash(f, b.Pos(0, 1, 0)*c), 'sideways 1 mm', clash(f, b.Pos(1, 0, 0)*c), 'dropped 1 mm', clash(f, b.Pos(0, 0, -1)*c))
    for n, o in (('reader', f), ('charger', c), ('joint-test', joint_test(f, c))):
        b.export_stl(o, str(OUT/f'Kindle-typewriter-v3-{n}.stl'), tolerance=.03, angular_tolerance=.15)
    b.export_stl(fit_test(p, r), str(OUT/'Kindle-typewriter-fit-test.stl'), tolerance=.03, angular_tolerance=.15)
