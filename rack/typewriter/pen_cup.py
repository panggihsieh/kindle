"""Pen cup around the rear battery dock of v1. The power bank stays in use. Units: mm.

It drops over the battery dock from above and closes around the outside of both cradles,
which stay open at the top for the power bank. Left of them is a small compartment, behind
them a row of cells. Right of them is a bay for the Type-C plug: its cable runs forward
through a channel in the front wall, along the cowl and through the arch to the Kindle.
The bay, its window and the channel are open at the bottom, so the cup goes on and off
with the cable in place.
Width, depth and cells are [cup] in params.toml. The front stays in place, close to the cowl;
a deeper cup reaches further back. Well past the base plate it gets a separate foot.
Thin walls with diamond openings save material; they print upright without support.
Does not fit v3. Same license as dock.py: CC BY-NC-SA 4.0, see ATTRIBUTION.txt.
"""
import build123d as b
import dock as d

HEIGHT = 100                                 # whole cup, from the base plate up
WALL, DIVIDER, BOTTOM = 1.8, 1.6, 2.0
LINER = 1.6                                  # low walls left and right of the cradles
FIT = d.P['cup']['gap']                      # per side around the cradles: this locates the cup
RELIEF, RELIEF_Z = .3, .6                    # wider mouth, for the spread of the first layers
BAY = 20                                     # least room for the cable beside the cradles
BAND, RIB, MESH = 18, 3.0, 21                # solid band at the bottom, ribs, pitch of the openings

DOCK_W, DOCK_D = d.BANK_W+8, d.BANK_D+8      # outside of the cradles
HOLE_W, HOLE_D = DOCK_W+2*FIT, DOCK_D+2*FIT  # opening of the cup around them
RIM_OUT = d.PORT['rim']+FIT+.1               # the rim of the Type-C opening sticks out
SIDE_OUT = DOCK_W/2+RIM_OUT+LINER            # outside of the low wall on the right
OUT_W, OUT_D = d.P['cup']['width'], d.P['cup']['depth']
FRONT_Y = d.BANK_Y-HOLE_D/2-WALL             # close to the cowl
REAR_Y = FRONT_Y+OUT_D
MID_Y = (FRONT_Y+REAR_Y)/2
CROSS_Y = d.BANK_Y+HOLE_D/2+DIVIDER/2        # wall between the power bank and the cells
Z0, RIM = d.FLOOR, d.FLOOR+d.BANK['grip']    # base plate, top of the cradles
TOP = Z0+HEIGHT
LOW_TOP, WALL_TOP = RIM+3, TOP-12            # low walls beside the cradles, dividers
FOOT = REAR_Y-d.REAR >= 24
FOOT_W, FOOT_D, FOOT_Y, SINK = OUT_W-30, 16, REAR_Y-14, .8               # SINK: how deep the foot sits in the cup
LIMITS = dict(width=(2*(SIDE_OUT+BAY+WALL), d.WIDTH), depth=(HOLE_D+2*WALL+DIVIDER+20, d.REAR+48-FRONT_Y))
if LIMITS['width'][0] > d.WIDTH:
    raise ValueError('the power bank leaves no room for its cable beside the cradles')
for name, (low, high) in LIMITS.items():
    if not low-.06 <= d.P['cup'][name] <= high+.06:
        raise ValueError(f'cup {name} must be {low:.1f} to {high:.1f} mm')

SHARES = [float(n) for n in d.P['cup']['cells'].split(':')]                 # "1:2:3": three cells, from left to right
if not (1 <= len(SHARES) <= 4 and min(SHARES) > 0):
    raise ValueError('cup cells must be 1 to 4 numbers above 0, such as 1:2:3')
INSIDE = OUT_W-2*WALL
CELLS = [n/sum(SHARES)*(INSIDE-DIVIDER*(len(SHARES)-1)) for n in SHARES]
if min(CELLS) < 10.95:
    raise ValueError(f'the narrowest cell would be {min(CELLS):.1f} mm, the least is 11 mm')
STARTS = [-INSIDE/2+sum(CELLS[:i])+i*DIVIDER for i in range(len(CELLS))]    # left side of each cell


def tunnel(p, q, h, flat):
    """Opening from the base plate up: straight sides of height h, then 45 degrees to a short bridge."""
    r = (q-p-flat)/2
    return [(p, Z0-1), (q, Z0-1), (q, Z0+h), (q-r, Z0+h+r), (p+r, Z0+h+r), (p, Z0+h)]


def diamonds(u0, u1, z0, z1):
    """Diamonds that fill a panel, never flatter than 45 degrees."""
    rib = RIB*2**.5
    n = max(1, int((u1-u0+rib)/MESH+.3))
    pu = (u1-u0+rib)/n
    m = int((z1-z0+rib)/pu)
    if m < 1 or pu-rib < 7:
        return []
    pz = (z1-z0+rib)/m
    a, c = (pu-rib)/2, (pu-rib)/2*pz/pu
    centres = [(i+.5, j+.5) for i in range(n) for j in range(m)]+[(i, j) for i in range(1, n) for j in range(1, m)]
    centres = [(u0-rib/2+i*pu, z0-rib/2+j*pz) for i, j in centres]
    return [[(u-a, z), (u, z-c), (u+a, z), (u, z+c)] for u, z in centres]


def openings():
    """Everything that is cut out to save material. Solid: the lowest band and the fit around the cradles."""
    low, high, edge = Z0+BAND, TOP-7, OUT_W/2-9
    front, back = (FRONT_Y+9, CROSS_Y-3), (CROSS_Y+4, REAR_Y-9)
    window = Z0+d.PORT['height']+20
    out = []
    across = lambda shapes, x0, x1: out.extend(d.yz(s, x0, x1) for s in shapes)
    along = lambda shapes, y0, y1: out.extend(d.xz(s, y0, y1) for s in shapes)
    for side in (-1, 1):
        x = sorted((side*(OUT_W/2-WALL-1), side*(OUT_W/2+1)))
        across(diamonds(*back, low, high), *x)
        across(diamonds(*front, low if side < 0 else window, high), *x)
    along(diamonds(-edge, edge, max(LOW_TOP, Z0+45), high), FRONT_Y-1, FRONT_Y+WALL+1)
    for x, w in zip(STARTS, CELLS):
        x0, x1 = max(x+3, -edge), min(x+w-3, edge)
        along(diamonds(x0, x1, low, high), REAR_Y-WALL-1, REAR_Y+1)
        along(diamonds(x0, x1, LOW_TOP, WALL_TOP-5), CROSS_Y-DIVIDER, CROSS_Y+DIVIDER)
    for x in STARTS[1:]:
        across(diamonds(CROSS_Y+4, REAR_Y-WALL-3, low, WALL_TOP-5), x-DIVIDER-.5, x+.5)
    return out


def walls():
    """Inside: the wall behind the power bank, the dividers and the low walls beside the cradles."""
    s = b.Pos(0, CROSS_Y, 0)*b.Box(OUT_W-1, DIVIDER, WALL_TOP, align=d.LOW)
    for x in STARTS[1:]:
        s += b.Pos(x-DIVIDER/2, (CROSS_Y+REAR_Y-1)/2, 0)*b.Box(DIVIDER, REAR_Y-1-CROSS_Y, WALL_TOP, align=d.LOW)
    for x0, x1 in ((-HOLE_W/2-LINER, -HOLE_W/2+1), (HOLE_W/2-1, SIDE_OUT)):
        s += b.Pos((x0+x1)/2, (FRONT_Y+1+CROSS_Y)/2, 0)*b.Box(x1-x0, CROSS_Y-FRONT_Y-1, LOW_TOP, align=d.LOW)
    return s


def pen_cup():
    s = d.block(0, MID_Y, Z0, OUT_W, OUT_D, HEIGHT, 9)
    s = b.fillet(s.edges().group_by(b.Axis.Z)[-1], .8)
    inside = lambda z, h: d.block(0, MID_Y, z, INSIDE, OUT_D-2*WALL, h, 9-WALL)
    s -= inside(Z0+BOTTOM, HEIGHT)-walls()
    # The cradles and the power bank, and the bay without a floor: the base plate is under it.
    s -= d.block(0, d.BANK_Y, Z0-1, HOLE_W, HOLE_D, HEIGHT+2, 4+FIT)
    s -= d.block(0, d.BANK_Y, Z0-1, HOLE_W+2*RELIEF, HOLE_D+2*RELIEF, 1+RELIEF_Z, 4+FIT)
    s -= inside(Z0-1, BOTTOM+2) & b.Pos(SIDE_OUT+100, CROSS_Y-DIVIDER/2-100, 0)*b.Box(200, 200, 50)
    # Way of the cable: Type-C opening, window for the hand, channel along the cowl to the arch.
    h = d.PORT['height']+1
    s -= d.yz(d.port(2.4+FIT), DOCK_W/2-.5, DOCK_W/2+RIM_OUT)
    s -= d.yz(tunnel(FRONT_Y+WALL, d.BANK_Y+min(d.PORT['width'], d.BANK_D-3)/2+3, h, 4), DOCK_W/2-5, SIDE_OUT+.5)
    half = min(12, d.BANK_Y-FRONT_Y-5)
    s -= d.yz(tunnel(d.BANK_Y-half, d.BANK_Y+half, h, 4), OUT_W/2-WALL-1, OUT_W/2+1)
    s -= d.xz(tunnel(-10, SIDE_OUT+14, 10, 20), FRONT_Y-1, FRONT_Y+WALL+.5)
    if FOOT:
        s -= d.block(0, FOOT_Y, Z0-1, FOOT_W+.4, FOOT_D+.4, SINK+1.1, 4.2)
    s = s-openings()
    s.color = '#d9a441'
    return s


def foot():
    """Strip under the back of the cup, glued into its recess. It takes the same adhesive feet as the stand."""
    s = d.block(0, FOOT_Y, 0, FOOT_W, FOOT_D, Z0+SINK, 4)
    for side in (-1, 1):
        s -= b.Pos(side*(FOOT_W/2-10), FOOT_Y, 0)*b.Cylinder(6.2, 2)
    s.color = '#d9a441'
    return s


def devices():
    """Power bank, its Type-C plug and a 4.2 mm cable to the plug room under the Kindle, for checks and pictures."""
    bank = b.Pos(0, d.BANK_Y, Z0+.01)*b.Box(d.BANK['width'], d.BANK['depth'], d.BANK['height'], align=d.LOW)
    x, y, lane = d.BANK['width']/2, d.BANK_Y, d.COWL_Y+2.55
    plug = b.Pos(x+11, y, Z0+12)*b.Box(22, min(12.4, d.BANK_D-4), 6.5)
    way = [(x+21, y, Z0+12), (x+26, y-3, Z0+10), (x+22, y-8, Z0+6), (x+19.5, y-11, Z0+4), (x+13, lane, Z0+3), (12, lane, Z0+3), (0, d.COWL_Y-8, Z0+3)]
    cable = b.Pos(*way[0])*b.Sphere(2.1)
    for p, q in zip(way, way[1:]):
        p, q = b.Vector(*p), b.Vector(*q)
        cable += b.Plane(p, z_dir=q-p)*b.Cylinder(2.1, (q-p).length, align=d.LOW)
        cable += b.Pos(*q)*b.Sphere(2.1)
    return dict(bank=bank, plug=plug, cable=cable)


def flat(cup):
    """Standing on the print bed, centred on the power bank."""
    return b.Pos(0, -d.BANK_Y, -Z0)*cup


if __name__ == '__main__':
    cup, body = pen_cup(), d.body()
    print('valid', cup.is_valid, 'solids', len(cup.solids()), 'size', [round(v, 2) for v in cup.bounding_box().size], 'cm3', round(cup.volume/1000, 1))
    print('clash seated', d.clash(cup, body), 'lifting', [d.clash(b.Pos(0, 0, z)*cup, body) for z in (.5, 5, 20, 40)])
    for k in (FIT-.05, FIT+.1):              # free just below the clearance, blocked just above it
        print(f'pushed {k:.2f} mm sideways', [d.clash(b.Pos(x, y, 0)*cup, body) for x, y in ((k, 0), (-k, 0), (0, k), (0, -k))])
    for n, o in devices().items():           # the cup also goes on and off with the power bank and the cable in place
        print(n, 'clash with the stand', d.clash(o, body), 'with the cup, seated and lifted', [d.clash(b.Pos(0, 0, z)*cup, o) for z in (0, 2, 8, 20, 50)])
    lean = b.Pos(0, d.BACK_Y, d.SLOT_Z)*b.Rot(-d.K['tilt'], 0, 0)
    reader = lean*b.Box(d.K['width'], d.K['thickness'], d.K['height'], align=(b.Align.CENTER, b.Align.MAX, b.Align.MIN))
    print('gap', FIT, 'cells', [round(w, 1) for w in CELLS], 'deep', round(REAR_Y-WALL-CROSS_Y-DIVIDER/2, 1))
    print('to the cowl', round(FRONT_Y-d.COWL_Y, 2), 'to the reader', round(cup.distance_to(reader), 1))
    print('limits', {n: [round(v, 1) for v in r] for n, r in LIMITS.items()})
    if FOOT:
        f = foot()
        print('foot', f.is_valid, [round(v, 1) for v in f.bounding_box().size], 'clash with cup', d.clash(f, cup), 'stand', d.clash(f, body))
        b.export_stl(b.Pos(0, -FOOT_Y, 0)*f, str(d.OUT/'Kindle-typewriter-pen-cup-foot.stl'), tolerance=.03, angular_tolerance=.15)
    b.export_stl(flat(cup), str(d.OUT/'Kindle-typewriter-pen-cup.stl'), tolerance=.03, angular_tolerance=.15)
