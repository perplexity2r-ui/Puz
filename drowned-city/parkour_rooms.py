import bpy,os
from mathutils import Vector
from interiors import templates,cutaway
p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Drowned-City.blend');bpy.ops.wm.open_mainfile(filepath=p);main=bpy.context.scene
levels,lift,entry,mats=templates(expanded=True);col=bpy.data.collections['13 / Интерьеры всех зданий'];changed=0
for c in col.children:
 for o in c.objects:
  if o.type!='MESH' or o.data.name not in ('Офис','Жилой этаж','Офис / архив'):continue
  i=int(o.name[len(c.name):].split(' / ')[1]);w=o.matrix_world.to_3x3().col[0].length;d=o.matrix_world.to_3x3().col[1].length
  kind=(i+sum(ord(x) for x in c.name))%5
  if min(w,d)<9.4:kind=0 if i%2 else 3
  elif 'гостиница' in c.name.lower() or 'отель' in c.name.lower():kind=4 if i%3 else 1
  o.data=levels[kind];o.name=f'{c.name} / {i:02} / {levels[kind].name}';changed+=1
print('Варианты этажей:',changed,flush=True)
preview=cutaway(([levels[0],levels[4],levels[1],levels[3]],lift,entry,mats));preview.name='Паркур внутри / офис, гостиница, мастерская';preview.cycles.samples=10;preview.render.resolution_percentage=68;preview.render.filepath='//Parkour-Interiors.jpg'
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=p,compress=True);bpy.ops.render.render(scene=preview.name,write_still=True)
