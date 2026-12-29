import build123d as b
from cad import model
from math import radians, tan, cos

def rack(angle=12, gap=12, power_width=70, power_depth=22):
    def block(x,y,z,w,d,h,r):
        s=b.Box(w,d,h,align=(b.Align.CENTER,b.Align.CENTER,b.Align.MIN))
        return b.Pos(x,y,z)*b.fillet(s.edges().filter_by(b.Axis.Z),r)
    # Retain the original front edge. The shallow rear bow reaches Y=117.
    rim=b.Wire([b.Line((-52,0),(52,0)),b.Line((52,0),(52,114)),
                b.ThreePointArc((52,114),(0,117),(-52,114)),
                b.Line((-52,114),(-52,0))])
    base=b.extrude(b.Face(rim),amount=5)
    base=b.fillet([e for e in base.edges().filter_by(b.Axis.Z) if e.center().Y>100],24)
    base=b.fillet([e for e in base.edges().filter_by(b.Axis.Z) if e.center().Y<1],11)
    base-=block(0,41,-1,24,60,7,5)
    base=b.fillet(base.edges().group_by(b.Axis.Z)[-1],1)
    t=tan(radians(angle))
    y=18+gap*cos(radians(angle))
    z=25.0  # from the underside, including the 5 mm base
    outline=[(9,4),(9,21),(13,41.5),(18+14*t,z+(y-18)*t+14),(18,z+(y-18)*t),(y,z),
             (y+(84-z)*t,84),(52,84),(62,18),(62,4)]
    arm=b.extrude(b.Plane.YZ*b.Polygon(*outline,align=None),amount=10,dir=(1,0,0))
    arm=b.fillet([e for e in arm.edges().filter_by(b.Axis.X) if e.center().Z>33],2.1)
    arm=b.fillet(arm.edges().filter_by(b.Axis.X, reverse=True),1.2)
    for x in (-42,32):
        base+=b.Pos(x,0,0)*arm
    # Bowed shield with a central button recess. Cable enters from above.
    wall=b.Wire([b.ThreePointArc((-35,12),(0,3),(35,12)),
                 b.Line((35,12),(35,16)),
                 b.ThreePointArc((35,16),(0,7),(-35,16)),
                 b.Line((-35,16),(-35,12))])
    shield=b.extrude(b.Face(wall),amount=41.5)
    shield -= b.Pos(0,10,55)*b.Cylinder(23,50,rotation=(90,0,0))
    shield=b.fillet([e for e in shield.edges() if e.bounding_box().min.Z>30 and e.length>8],1.0)
    base+=shield
    # Two open corner cradles keep both broad faces accessible.
    for side in (-1,1):
        cheek=block(side*(power_width/2-9),81,4,26,power_depth+8,42,4)
        cheek-=block(side*(power_width/2-15),81,3,30,power_depth,45,1)
        cheek=b.fillet(cheek.edges().group_by(b.Axis.Z)[-1],1.5)
        base+=cheek
    # 12 mm adhesive feet, 0.2 mm radial clearance, 1 mm recess.
    for x in (-34,34):
        for pad_y in (9,107):
            base-=b.Pos(x,pad_y,0)*b.Cylinder(6.2,2)
    assert base.is_valid and len(base.solids())==1
    base.color='#40777b'
    return base

@model
def stable117_dock():
    return rack()

if __name__=='__main__':
    doc=stable117_dock()
    b.export_stl(doc.shape & (b.Pos(-60,50,50)*b.Box(120,200,130)), 'section.stl')
    doc.export('Kindle-QI10000-usb25-stable117.stl')
    from struct import iter_unpack,pack
    from collections import Counter
    from pathlib import Path
    p=Path('Kindle-QI10000-usb25-stable117.stl')
    raw=p.read_bytes()
    edges=Counter()
    out=bytearray(raw[:84])
    for f in iter_unpack('<12fH',raw[84:]):
        v=[round(x,5) for x in f[3:12]]
        a,b,c=tuple(v[:3]),tuple(v[3:6]),tuple(v[6:])
        edges.update([(a,b),(b,c),(c,a)])
        out.extend(pack('<12fH',*f[:3],*v,0))
    assert all(n==1 and edges[b,a]==1 for (a,b),n in edges.items())
    p.write_bytes(out)
