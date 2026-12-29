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
b.ops.wm.stl_import(filepath=os.path.abspath('Kindle-QI10000-usb25-stable117.stl'))
stand=b.context.object;stand.data.materials.append(teal)
def box(p,d,m,r=0,parent=None):
 b.ops.mesh.primitive_cube_add(size=1)
 o=b.context.object;o.dimensions=d;b.ops.object.transform_apply(location=False,rotation=False,scale=True)
 o.parent=parent;o.location=p;o.data.materials.append(m)
 if r:
  mod=o.modifiers.new('radius','BEVEL');mod.width=r;mod.segments=10
  o.modifiers.new('normals','WEIGHTED_NORMAL')
 return o
floor=box((0,0,-5),(2500,2500,10),white)
b.ops.object.empty_add(location=(0,29.738,25.0))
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
box((0,81,79),(68,20,148),black,5)

box((0,91,131),(33,1,12),ink,.45)
label('100%',(0,91.6,131),6,paper,None,True)
for r in [21,23]:
 b.ops.mesh.primitive_torus_add(major_radius=r,minor_radius=.65,location=(0,91,84),rotation=(math.pi/2,0,0))
 b.context.object.data.materials.append(gray)
label('e-Power',(0,91.1,52),6,paper,None,True)
for x,h in [(-23,114),(-7,68),(7,68),(23,114)]:
 box((x,71,13+h/2),(11,1,h),ink,.48)
 if x!=-7:
  box((x,70.4,13+h/2),(7,1,h-4),gray,.4)
  box((x,70,h+5),(10,2,13),black,.8)
target=Vector((0,49,89))
def aim(o):o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler()
for p,power,size in [((-230,-210,370),2250000,285),((200,180,300),1850000,210),((190,-180,120),660000,210)]:
 b.ops.object.light_add(type='AREA',location=p);o=b.context.object;aim(o);o.data.energy=power;o.data.shape='DISK';o.data.size=size
b.ops.object.camera_add()
s.camera=c=b.context.object;c.data.type='ORTHO';c.data.ortho_scale=246;c.data.clip_end=3000

orange=mat('amber',(.95,.23,.022))

box((0,-5,-5),(10,6,10),orange,1.2,k)
box((0,-.5,-7),(10,14,6),orange,1.25,k)
box((0,-5,-.5),(9,5,3),black,.6,k)
box((-7,70.5,15),(9,3,7),orange,1)
# Smooth flat ribbon, broad side across the cradle
points=[]
for pts in [[(0,33,17.12),(0,43,15),(-7,45,5),(-7,54,5)],[(-7,54,5),(-7,64,5),(-7,70,6),(-7,70,14)]]:
 a,d,e,f=map(Vector,pts)
 for i in range(41):
  if i==0 and points:continue
  u=i/40;v=1-u;points.append(a*v**3+3*d*u*v*v+3*e*u*u*v+f*u**3)
print('length',sum((a-d).length for a,d in zip(points,points[1:])),flush=True)
verts=[];faces=[]
for i,p in enumerate(points):
 t=(points[min(i+1,len(points)-1)]-points[max(0,i-1)]).normalized()
 n=t.cross(Vector((1,0,0))).normalized();w=n.cross(t)
 for j,(x,y) in enumerate([(-3,-.85),(3,-.85),(3,.85),(-3,.85)]):
  verts.append(p+x*w+y*n)
  if i:
   q=i*4+j;r=i*4+(j+1)%4;faces.append((q-4,r-4,r,q))
mesh=b.data.meshes.new('flat');mesh.from_pydata(verts,[],faces);o=b.data.objects.new('Micro USB',mesh);s.collection.objects.link(o);mesh.materials.append(orange)
m=o.modifiers.new('soft','BEVEL');m.width=.3;m.segments=3
s.render.resolution_x=1200;s.render.resolution_y=1050
def shot(name,pos,at,size):
 global target
 target=Vector(at);c.location=pos;aim(c);c.data.ortho_scale=size;s.render.filepath=os.path.abspath(name+'.png');b.ops.render.render(write_still=True)
shot('front',(240,-520,235),(0,50,96),285)
floor.hide_render=True
shot('under',(130,-170,-470),(0,55,0),151)
floor.hide_render=False
stand.hide_render=True
b.ops.wm.stl_import(filepath=os.path.abspath('section.stl'))
b.context.object.data.materials.append(teal)
s.render.resolution_y=720
shot('route',(510,-10,50),(0,47,24),123)
