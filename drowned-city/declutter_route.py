import bpy,gzip,json,os,math
from mathutils import Vector
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
asset=os.path.join(root,'assets','sky-blocks.json.gz');project=os.path.join(root,'drowned-city','Drowned-City.blend')
with gzip.open(asset,'rt',encoding='utf8') as f:data=json.load(f)
count=data.get('routeCount',2);blocks=data['blocks'];route=blocks[-count:];others=blocks[:-count]
# Open a clear visual corridor either side of the roof-to-office sequence.
def distract(b):
 _,x,y,z,*_=b
 if not (-42<z<18 and 23<y<61):return False
 cx=2.7+max(0,min(1,(-z-7.75)/13.58))*6.05
 return abs(x-cx)<(24 if z<-4 else 17)
removed=[b for b in others if distract(b)];data['blocks']=[b for b in others if not distract(b)]+route
bpy.ops.wm.open_mainfile(filepath=project);s=bpy.context.scene;c=bpy.data.collections['16 / Летающие фрагменты зданий'];n=0
for o in list(c.objects):
 if o.type!='MESH' or o.name.startswith('Маршрут /'):continue
 p=o.location
 if any((p.x-b[1])**2+(p.y+b[3])**2+(p.z-b[2])**2<.001 for b in removed):bpy.data.objects.remove(o,do_unlink=True);n+=1
print('Убрано вокруг маршрута:',len(removed),'игровых и',n,'Blender-фрагментов',flush=True)
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=project,compress=True)
with gzip.open(asset,'wt',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,separators=(',',':'))
