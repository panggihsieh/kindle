from pathlib import Path
exec(Path('render.py').read_text().split("shot('front'")[0])
for m in b.data.materials:
 if m.name in ['spruce','graphite','charcoal','ink','paper','ivory','amber']:
  color=m.diffuse_color[:]
  m.use_nodes=True
  m.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=color
s.cycles.samples=12
shot('assembly-rear',(-320,480,265),(0,52,96),266)
shot('assembly-front',(335,-480,270),(0,51,96),276)
