import bpy,gzip,json,os
from mathutils import Vector
from breaches import cut_geometry
from interiors import key_for
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));p=root+'/drowned-city/Drowned-City.blend'
def read(p):
 with gzip.open(p,'rt',encoding='utf8') as f:return json.load(f)
a=read(root+'/assets/sky-blocks.json.gz');orig=read('/tmp/sky-original.gz');n=a['routeCount'];old=a['blocks'][:-n];route=a['blocks'][-n:];missing=[b for b in orig['blocks'] if b not in old]
a['blocks']=orig['blocks']+route
bpy.ops.wm.open_mainfile(filepath=p);s=bpy.context.scene;col=bpy.data.collections['16 / Летающие фрагменты зданий']
for i,x,y,z,k,turn,_,_ in missing:
 label=a['meshes'][i]['name'];m=next(o.data for o in col.objects if o.name.split('.')[0]==label);o=bpy.data.objects.new(label,m);col.objects.link(o);o.location=(x,-z,y);o.rotation_euler.z=turn;o.scale=(k,k,k)
print('Восстановлено:',len(missing))
label='Разбитая гостиница';first=next(o for o in bpy.data.collections['13 / Интерьеры всех зданий'].children[label].objects if ' / 01 / ' in o.name);bpy.context.view_layer.update();F=first.matrix_world.inverted();ncut=0
# Room for a landing beside the launch line; remove only objects above the roof finish.
for o in list(s.objects):
 if key_for(o)!=label or not any(c.name.startswith(('01 /','02 /')) for c in o.users_collection):continue
 for bounds in [(-.086,.18,-.34,.48,10.057,11.55),(-.16,.21,-.38,-.15,10.057,11.55)]:
  x,X,y,Y,z,Z=bounds;planes=[(Vector((1,0,0)),X),(Vector((-1,0,0)),-x),(Vector((0,1,0)),Y),(Vector((0,-1,0)),-y),(Vector((0,0,1)),Z),(Vector((0,0,-1)),-z)]
  if cut_geometry(o,F@o.matrix_world,planes,bounds):ncut+=1
print('Правки геометрии крыши:',ncut)
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=p,compress=True)
with gzip.open(root+'/assets/sky-blocks.json.gz','wt',encoding='utf8') as f:json.dump(a,f,ensure_ascii=False,separators=(',',':'))
