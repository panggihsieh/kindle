import bpy as b, math, os
from mathutils import Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=10
s.cycles.use_denoising=True
s.render.resolution_x=s.render.resolution_y=1400
s.render.resolution_percentage=100
s.world=b.data.worlds.new('studio')
s.world.color=(.42,.46,.52)
def mat(name,c):
 m=b.data.materials.new(name);m.diffuse_color=(*c,1);m.roughness=.54;return m
teal=mat('spruce',(.026,.17,.18));gray=mat('graphite',(.124,.135,.145));black=mat('charcoal',(.024,.029,.036));ink=mat('ink',(.01,.012,.015));paper=mat('paper',(.72,.73,.68));white=mat('ivory',(.79,.765,.71))
b.ops.wm.stl_import(filepath=os.path.abspath('Kindle-QI10000-slim.stl'))
b.context.object.data.materials.append(teal)
def box(p,d,m,r=0,parent=None):
 b.ops.mesh.primitive_cube_add(size=1)
 o=b.context.object;o.dimensions=d;b.ops.object.transform_apply(location=False,rotation=False,scale=True)
 o.parent=parent;o.location=p;o.data.materials.append(m)
 if r:
  mod=o.modifiers.new('radius','BEVEL');mod.width=r;mod.segments=10
  o.modifiers.new('normals','WEIGHTED_NORMAL')
 return o
box((0,0,-5),(2500,2500,10),white)
b.ops.object.empty_add(location=(0,29.738,15.505))
k=b.context.object;k.rotation_euler.x=-math.radians(12)
box((0,-5.05,86),(120,10.1,172),gray,5,k)
box((0,-10.1,89),(94,.45,125),black,.2,k)
box((0,-10.4,89),(91,.25,122),paper,.1,k)
box((0,-10.25,14),(18,1,5),black,.45,k)
for z in [13,14,15]:box((0,-10.8,z),(10,.3,.38),gray,0,k)
def label(t,p,size,m,parent=None,back=False):
 b.ops.object.text_add()
 o=b.context.object;o.parent=parent;o.location=p;o.rotation_euler=(math.pi/2,0,math.pi if back else 0)
 f=o.data;f.body=t;f.align_x='CENTER';f.align_y='CENTER';f.size=size;f.materials.append(m)
label('kindle',(0,-10.2,159),7,paper,k)
b.ops.mesh.primitive_plane_add(size=1)
o=b.context.object;o.parent=k;o.location=(0,-10.55,89);o.rotation_euler.x=math.pi/2;o.scale=(91,121.33,1)
m=mat('display',(.7,.7,.7));m.use_nodes=True
tex=m.node_tree.nodes.new('ShaderNodeTexImage');tex.image=b.data.images.load(os.path.abspath('screen.png'))
m.node_tree.links.new(tex.outputs[0],m.node_tree.nodes.get('Principled BSDF').inputs[0]);o.data.materials.append(m)
box((0,93,79),(68,20,148),black,5)
label('e-Power',(0,103.1,118),7,paper,None,True)
label('QI10000',(0,103.1,108),3,gray,None,True)
for i in range(4):box((i*4-6,103,133),(1.5,.3,1.5),paper,.1)
for x,w in [(-18,13),(0,9),(18,13)]:box((x,93,153),(w,5,.3),ink,.1)
target=Vector((0,49,89))
def aim(o):o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
for p,power,size in [((-230,-210,370),2250000,285),((200,180,300),1850000,210),((190,-180,120),660000,210)]:
 b.ops.object.light_add(type='AREA',location=p);o=b.context.object;aim(o);o.data.energy=power;o.data.shape='DISK';o.data.size=size
b.ops.object.camera_add()
s.camera=c=b.context.object;c.data.type='ORTHO';c.data.ortho_scale=246;c.data.clip_end=3000

orange=mat('amber',(.95,.23,.022))
# Right-angle micro-B exits toward the back
box((0,24,12.6),(11,8,9),black,1.6)
box((0,28,11),(8,8,5.6),orange,1.3)
# Right-angle USB-A exits toward the right
box((18,93,158),(16,9,10),black,1.6)
box((28,93,159),(10,7,6),orange,1.4)
path=[(0,30,11),(0,41,11),(5,55,12),(20,65,16),(36,71,23),(44,73,38),(45,75,79),(45,77,126),(44,82,147),(40,90,157),(32,93,159),(30,93,159)]
cu=b.data.curves.new('lead','CURVE');cu.dimensions='3D';cu.bevel_depth=1.85;cu.bevel_resolution=6;cu.resolution_u=24
sp=cu.splines.new('BEZIER');sp.bezier_points.add(len(path)-1)
for pt,v in zip(sp.bezier_points,path):
 pt.co=v;pt.handle_left_type=pt.handle_right_type='AUTO'
o=b.data.objects.new('USB',cu);s.collection.objects.link(o);o.data.materials.append(orange)
s.render.resolution_x=s.render.resolution_y=1150
for name,p,t,scale in [('wire-side',(540,-125,230),(0,52,89),238),('wire-back',(460,366,310),(0,52,90),248),('wire-detail',(105,-380,38),(0,33,21),105)]:
 target=Vector(t);c.data.ortho_scale=scale;c.location=p;aim(c);s.render.filepath=os.path.abspath(name+'.png');b.ops.render.render(write_still=True)
