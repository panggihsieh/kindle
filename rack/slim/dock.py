import build123d as b
from cad import model
from math import radians, tan, cos

def rack(angle=12, gap=12, power_width=70, power_depth=22):
    def block(x,y,z,w,d,h,r):
        s=b.Box(w,d,h,align=(b.Align.CENTER,b.Align.CENTER,b.Align.MIN))
        return b.Pos(x,y,z)*b.fillet(s.edges().filter_by(b.Axis.Z),r)
    base=block(0,57,0,104,114,5,11)-block(0,24,-1,48,82,7,8)
    base=b.fillet(base.edges().group_by(b.Axis.Z)[-1],1)
    t=tan(radians(angle))
    y=18+gap*cos(radians(angle))
    z=18-(y-18)*t
    outline=[(9,4),(9,10),(13,27),(18+9*t,27),(18,18),(y,z),
             (y+(84-z)*t,84),(52,84),(62,18),(62,4)]
    arm=b.extrude(b.Plane.YZ*b.Polygon(*outline,align=None),amount=10,dir=(1,0,0))
    arm=b.fillet([e for e in arm.edges().filter_by(b.Axis.X) if e.center().Z>22],2.1)
    arm=b.fillet(arm.edges().filter_by(b.Axis.X, reverse=True),1.2)
    for x in (-42,32):
        base+=b.Pos(x,0,0)*arm
    # Two open corner cradles keep both broad faces accessible.
    for side in (-1,1):
        cheek=block(side*(power_width/2-9),93,4,26,power_depth+8,42,4)
        cheek-=block(side*(power_width/2-15),93,3,30,power_depth,45,1)
        cheek=b.fillet(cheek.edges().group_by(b.Axis.Z)[-1],1.5)
        base+=cheek
    assert base.is_valid and len(base.solids())==1
    base.color='#40777b'
    return base

@model
def kindle_dock():
    return rack()

if __name__=='__main__':
    doc=kindle_dock()
    doc.export('Kindle-QI10000-slim.stl')
    from struct import iter_unpack,pack
    from collections import Counter
    from pathlib import Path
    p=Path('Kindle-QI10000-slim.stl')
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


