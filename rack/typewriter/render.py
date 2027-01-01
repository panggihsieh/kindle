"""Assembly pictures. Run after dock.py: blender -b -P render.py

gui.py sets DOCK_OUT to the folder of one built size, and gets only its front picture.
"""
import bpy, json, math, os
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__))
ONE = os.environ.get('DOCK_OUT')
DIR = ONE or HERE
L = json.load(open(os.path.join(DIR, 'layout.json')))
K, B = L['kindle'], L['bank']
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = 'CYCLES'; s.cycles.samples = 24; s.cycles.use_denoising = True
s.world = bpy.data.worlds.new('studio'); s.world.color = (.42, .46, .52)

def mat(name, c, rough=.54):
    m = bpy.data.materials.new(name); m.diffuse_color = (*c, 1); m.use_nodes = True
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (*c, 1); p.inputs['Roughness'].default_value = rough
    return m
teal, black = mat('spruce', (.026, .17, .18)), mat('charcoal', (.024, .029, .036))
gray, ink = mat('graphite', (.124, .135, .145)), mat('ink', (.01, .012, .015))
paper, white, orange = mat('paper', (.72, .73, .68)), mat('ivory', (.79, .765, .71)), mat('amber', (.95, .23, .022))

def stl(name, m, z=0):
    bpy.ops.wm.stl_import(filepath=os.path.join(DIR, name)); o = bpy.context.object
    o.location.z = z; o.data.materials.append(m); return o
body = stl('Kindle-typewriter-body.stl', teal); stl('Kindle-typewriter-roller.stl', black, L['lip'])

def box(p, d, m, r=0, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1); o = bpy.context.object
    o.dimensions = d; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.parent = parent; o.location = p; o.data.materials.append(m)
    if r:
        q = o.modifiers.new('r', 'BEVEL'); q.width = r; q.segments = 8
    return o
def label(t, p, size, m, parent=None, back=False):
    bpy.ops.object.text_add(); o = bpy.context.object
    o.parent = parent; o.location = p; o.rotation_euler = (math.pi/2, 0, math.pi if back else 0)
    f = o.data; f.body = t; f.align_x = f.align_y = 'CENTER'; f.size = size; f.materials.append(m)

floor = box((0, 0, -5), (2500, 2500, 10), white)
bpy.ops.object.empty_add(location=(0, L['back_y'], L['slot_z'])); k = bpy.context.object
k.rotation_euler.x = -math.radians(K['tilt'])
w, h, t = K['width'], K['height'], K['thickness']
box((0, -t/2, h/2), (w, t, h), gray, min(5, t/2-.1), k)
if K['home_button']:
    for i in (-1, 0, 1): box((0, -t-.2, K['home_button']+i), (10, .5, .4), paper, 0, k)
bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object
# Same screen size rule as gui.html: 3:4, from the list or from the room on the front.
known = [d for d in json.load(open(os.path.join(HERE, 'devices.json'), encoding='utf-8')) if all(d[n] == K[n] for n in ('height', 'width', 'thickness'))]
sw = known[0]['inches']*25.4*.6 if known else min(w-14, (h-K['screen_bottom']-12)*.75)
o.parent = k; o.location = (0, -t-.3, K['screen_bottom']+sw*2/3); o.rotation_euler.x = math.pi/2; o.scale = (sw, sw*4/3, 1)
m = mat('display', (.7, .7, .7)); tex = m.node_tree.nodes.new('ShaderNodeTexImage')
tex.image = bpy.data.images.load(os.path.join(HERE, 'screen.png'))
m.node_tree.links.new(tex.outputs[0], m.node_tree.nodes['Principled BSDF'].inputs[0]); o.data.materials.append(m)

stand = set(bpy.data.objects)
y, back = L['bank_y'], L['bank_y']+B['depth']/2
box((0, y, L['bank_z']+B['height']/2), (B['width'], B['depth'], B['height']), black, 5)
box((0, back, 131), (33, 1, 12), ink, .45); label('100%', (0, back+.6, 131), 6, paper, None, True)
for r in (21, 23):
    bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=.65, location=(0, back, 84), rotation=(math.pi/2, 0, 0))
    bpy.context.object.data.materials.append(gray)
# Plug and cable, for illustration only.
box((0, -t/2, -5), (10, 6, 10), orange, 1.2, k); box((0, -t/2+4.5, -7), (10, 14, 6), orange, 1.2, k)
c = bpy.data.curves.new('cable', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = 1.6
sp = c.splines.new('BEZIER'); front = y-B['depth']/2
pts = [(0, L['back_y']+4, 17.5), (0, front-15, 8), (0, front-2, 16)]
sp.bezier_points.add(len(pts)-1)
for q, v in zip(sp.bezier_points, pts): q.co = v; q.handle_left_type = q.handle_right_type = 'AUTO'
o = bpy.data.objects.new('cable', c); s.collection.objects.link(o); c.materials.append(orange)
x, z = B['width']/2, L['bank_z']+L['port']['height']/2                 # Type-C plug in the right side of the power bank
box((x+11, y, z), (22, 6.5, 12), gray, 1.5)
c = bpy.data.curves.new('charger', 'CURVE'); c.dimensions = '3D'; c.bevel_depth = 1.9
sp = c.splines.new('BEZIER'); pts = [(x+21, y, z), (x+45, y+4, 4), (x+80, y+40, 2), (x+90, y+110, 2)]
sp.bezier_points.add(len(pts)-1)
for q, v in zip(sp.bezier_points, pts): q.co = v; q.handle_left_type = q.handle_right_type = 'AUTO'
o = bpy.data.objects.new('charger', c); s.collection.objects.link(o); c.materials.append(gray)
extras = set(bpy.data.objects)-stand                                   # battery, plugs and cables

def aim(o, at): o.rotation_euler = (Vector(at)-o.location).to_track_quat('-Z', 'Y').to_euler()
for p, power, size in (((-230, -210, 370), 2250000, 285), ((200, 180, 300), 1850000, 210), ((190, -180, 120), 660000, 210)):
    bpy.ops.object.light_add(type='AREA', location=p); o = bpy.context.object
    aim(o, (0, 30, 80)); o.data.energy = power; o.data.shape = 'DISK'; o.data.size = size
bpy.ops.object.camera_add(); s.camera = cam = bpy.context.object
cam.data.type = 'ORTHO'; cam.data.clip_end = 3000
s.render.resolution_x, s.render.resolution_y = 1100, 1000
def shot(name, pos, at, size):
    cam.location = pos; aim(cam, at); cam.data.ortho_scale = size
    s.render.filepath = os.path.join(DIR, name+'.png'); bpy.ops.render.render(write_still=True)
big = max(1, (h+70)/242, L['size'][0]/150)      # larger readers need a wider view
mid = (h-4)/2
shot('front', (260, -520, 300), (0, 28, mid), 280*big)
if not ONE:
    shot('rear', (-300, 495, 315), (0, 28, mid-4), 280*big)
    shot('port', (470, 150, 210), (20, y-5, 32), 150)
    for o in extras | {body}: o.hide_render = True                      # v3: the charger lifted off the reader
    stl('Kindle-typewriter-v3-reader.stl', teal); stl('Kindle-typewriter-v3-charger.stl', teal, 62)
    shot('v3', (-300, 495, 315), (0, 40, mid-20), 250*big)
