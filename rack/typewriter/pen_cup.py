"""Pen cup around the rear battery dock of v1. The power bank stays in use. Units: mm.

It drops over the battery dock from above and closes around the outside of both cradles,
which stay open at the top for the power bank. Left of them is a small compartment, behind
them a row of cells. Right of them is room for the Type-C plug: its cable goes up, over the
front edge of the right cradle, down between the two cradles and straight on through a channel
in the middle of the front wall and the arch to the Kindle. Nothing of the cup is below the
cable, so the cup goes on and off with the cable in place. The outer right side is closed.
Width, depth and cells are [cup] in params.toml. The front stays in place, close to the cowl;
a deeper cup reaches further back. Well past the base plate it gets a separate foot.
Thin closed walls save material, and every free edge is thicker. Prints upright without support.
Does not fit v3. Same license as dock.py: CC BY-NC-SA 4.0, see ATTRIBUTION.txt.
"""
import build123d as b
import dock as d

HEIGHT = max(100, d.BANK['grip']+20)         # whole cup, from the base plate up; the cable passes over the cradles
WALL, DIVIDER, BOTTOM = 1.8, 1.6, 2.0
LIP, LIP_H = 1.8, 5                          # the upper and lower edges are thicker by LIP, towards the inside
FRAME = 2.4                                  # width of the thicker edge around the openings
LINER = 1.6                                  # low walls left and right of the cradles
FIT = d.P['cup']['gap']                      # per side around the cradles: this locates the cup
RELIEF, RELIEF_Z = .3, .6                    # wider mouth, for the spread of the first layers
BAY = 20                                     # least room for the cable beside the cradles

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


def frame(p, q, h, flat):
    """The same opening, larger by FRAME all around."""
    k = FRAME*(2**.5-1)
    return tunnel(p-FRAME, q+FRAME, h+k, flat+2*k)


CHANNEL = (-10, 10, 20, 6)                            # for the cable, between the cradles


def bead(c):
    """Section of the thicker upper edge of a divider."""
    w, z = DIVIDER/2, WALL_TOP-3
    return [(c-w, z-w), (c+w, z-w), (c+2*w, z), (c+2*w, WALL_TOP), (c-2*w, WALL_TOP), (c-2*w, z)]


def room(z, top):
    """Inside of the cup, narrower at the lower and upper edges, with 45 degree steps."""
    wide, narrow = (INSIDE, OUT_D-2*WALL, 9-WALL), (INSIDE-2*LIP, OUT_D-2*WALL-2*LIP, 9-WALL-LIP)
    low, high = Z0+LIP_H+LIP, TOP-LIP_H-LIP
    layer = lambda size, z0, z1: d.block(0, MID_Y, z0, size[0], size[1], z1-z0, size[2])
    step = lambda z, up: b.extrude(b.Pos(0, MID_Y, z)*b.RectangleRounded(*wide), amount=LIP, dir=(0, 0, up), taper=45)
    s = layer(narrow, z, min(top, low-LIP))
    if top > low:
        s += step(low, -1)
        s += layer(wide, low, high)
        s += step(high, 1)
        s += layer(narrow, high+LIP, top)
    return s


def walls():
    """Inside: the wall behind the power bank, the dividers and the low walls beside the cradles."""
    s = b.Pos(0, CROSS_Y, 0)*b.Box(OUT_W-1, DIVIDER, WALL_TOP, align=d.LOW)
    s += d.yz(bead(CROSS_Y), .5-OUT_W/2, OUT_W/2-.5)
    for x in STARTS[1:]:
        s += b.Pos(x-DIVIDER/2, (CROSS_Y+REAR_Y-1)/2, 0)*b.Box(DIVIDER, REAR_Y-1-CROSS_Y, WALL_TOP, align=d.LOW)
        s += d.xz(bead(x-DIVIDER/2), CROSS_Y, REAR_Y-1)
    for x0, x1 in ((-HOLE_W/2-LINER, -HOLE_W/2+1), (HOLE_W/2-1, SIDE_OUT)):
        s += b.Pos((x0+x1)/2, (FRONT_Y+1+CROSS_Y)/2, 0)*b.Box(x1-x0, CROSS_Y-FRONT_Y-1, LOW_TOP, align=d.LOW)
    return s


def pen_cup():
    s = d.block(0, MID_Y, Z0, OUT_W, OUT_D, HEIGHT, 9)
    s = b.fillet(s.edges().group_by(b.Axis.Z)[-1], .8)
    s -= room(Z0+BOTTOM, TOP+1)-walls()
    s += d.xz(frame(*CHANNEL), FRONT_Y-1.2, FRONT_Y+.5) & b.Pos(0, 0, Z0)*b.Box(400, 400, 100, align=d.LOW)
    # The cradles and the power bank, and the bay without a floor: the base plate is under it.
    s -= d.block(0, d.BANK_Y, Z0-1, HOLE_W, HOLE_D, LOW_TOP-Z0+2, 4+FIT)
    s -= d.block(0, d.BANK_Y, Z0-1, HOLE_W+2*RELIEF, HOLE_D+2*RELIEF, 1+RELIEF_Z, 4+FIT)
    s -= room(Z0-1, Z0+BOTTOM+1) & b.Pos(SIDE_OUT+100, CROSS_Y-DIVIDER/2-100, 0)*b.Box(200, 200, 50)
    # Way of the cable. Of the low wall on the right only the part behind a slope stays, for the fit.
    s -= d.yz(d.port(2.4+FIT), DOCK_W/2-.5, DOCK_W/2+RIM_OUT)
    y0, y, top = FRONT_Y+WALL, d.BANK_Y+min(d.PORT['width'], d.BANK_D-3)/2+3, LOW_TOP+1
    z = min(Z0+d.PORT['height']+1, top-.1)
    run = min(top-z, y-y0-6)                                      # 45 degrees or steeper, and 6 mm for the cable
    s -= d.yz([(y0, Z0-1), (y, Z0-1), (y, z), (y-run, top), (y0, top)], DOCK_W/2-5, SIDE_OUT+.5)
    s -= d.xz(tunnel(*CHANNEL), FRONT_Y-2, FRONT_Y+WALL+.5)
    if FOOT:
        s -= d.block(0, FOOT_Y, Z0-1, FOOT_W+.4, FOOT_D+.4, SINK+1.1, 4.2)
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
    x, y = d.BANK['width']/2, d.BANK_Y
    lane = (FRONT_Y+WALL+y-d.BANK['depth']/2)/2                   # between the front wall and the power bank
    plug = b.Pos(x+11, y, Z0+12)*b.Box(22, min(12.4, d.BANK_D-4), 6.5)
    way = [(x+21, y, Z0+12), (x+23, y-2, Z0+16), (x+19, lane+2, RIM-6), (x+10, lane, RIM+2.3), (11, lane, RIM+2.3),
           (6, lane, RIM-4), (4, lane, Z0+10), (0, FRONT_Y-4, Z0+5), (0, d.COWL_Y-8, Z0+4)]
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
    print('to the cowl', round(cup.bounding_box().min.Y-d.COWL_Y, 2), 'to the reader', round(cup.distance_to(reader), 1))
    print('limits', {n: [round(v, 1) for v in r] for n, r in LIMITS.items()})
    if FOOT:
        f = foot()
        print('foot', f.is_valid, [round(v, 1) for v in f.bounding_box().size], 'clash with cup', d.clash(f, cup), 'stand', d.clash(f, body))
        b.export_stl(b.Pos(0, -FOOT_Y, 0)*f, str(d.OUT/'Kindle-typewriter-pen-cup-foot.stl'), tolerance=.03, angular_tolerance=.15)
    b.export_stl(flat(cup), str(d.OUT/'Kindle-typewriter-pen-cup.stl'), tolerance=.03, angular_tolerance=.15)
