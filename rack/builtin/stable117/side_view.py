from pathlib import Path
exec(Path('assembly_view.py').read_text().split("shot('assembly-rear'")[0])
floor.hide_render=True
b.ops.object.select_all(action='DESELECT')
for obj in s.objects:
 if obj.type in {'MESH','FONT'} and obj!=floor:obj.select_set(True)
b.context.view_layer.objects.active=stand
b.ops.object.convert(target='MESH')
b.ops.object.transform_apply(location=False,rotation=False,scale=True)
s.unit_settings.scale_length=.001
roots=[o for o in s.objects if o.type=='MESH' and o!=floor and not o.parent]
for o in roots+[k]:
 o.location*=.001
 o.scale*=.001
b.ops.export_scene.gltf(filepath=os.path.abspath('Kindle-kit.glb'),use_selection=True,export_yup=True)
for o in roots+[k]:
 o.location*=1000
 o.scale*=1000
floor.hide_render=False
shot('rear',(-300,495,315),(0,60,90),265)
floor.hide_render=True
target=Vector((0,58,0))
b.ops.object.light_add(type='AREA',location=(-145,120,-210))
o=b.context.object;aim(o);o.data.energy=950000;o.data.size=140
shot('feet',(0,100,-480),(0,58,0),160)
