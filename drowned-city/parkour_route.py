import bpy,sys,os,json,gzip,math,random
from mathutils import Vector
from interiors import Kit,key_for
from breaches import cut_geometry
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
p=os.path.join(root,'drowned-city/Drowned-City.blend');bpy.ops.wm.open_mainfile(filepath=p);s=bpy.context.scene
col=bpy.data.collections.new('17 / Паркур — гостиница и офис');s.collection.children.link(col)
floors=bpy.data.collections['13 / Интерьеры всех зданий'];name='Соседний корпус';hotel='Разбитая гостиница';bpy.context.view_layer.update()
def floor(name,i):return next(o for o in floors.children[name].objects if f' / {i:02} / ' in o.name)
F=floor(name,10).matrix_world.copy();H=floor(hotel,1).matrix_world.copy()
def clear(obj,frame,box):
 a,b,c,d,e,f=box;planes=[(Vector((1,0,0)),b),(Vector((-1,0,0)),-a),(Vector((0,1,0)),d),(Vector((0,-1,0)),-c),(Vector((0,0,1)),f),(Vector((0,0,-1)),-e)];return cut_geometry(obj,frame.inverted()@obj.matrix_world,planes,box)
for o in list(s.objects):
 if o.type!='MESH':continue
 if key_for(o)==name:
  if o==floor(name,10):clear(o,F,(-.148,.154,-.55,-.25,.016,.86))
  elif not any(c==floors.children[name] for c in o.users_collection):clear(o,F,(-.148,.154,-.67,-.455,.012,.88))
 if key_for(o)==hotel and any(c.name.startswith(('01 /','02 /')) for c in o.users_collection):
  # Keep the roof slab; trim clutter and parapet only in the approach to the edge.
  clear(o,H,(-.067,.153,.117,.542,10.068,11.3))
con=bpy.data.materials['Обломки / сколотый бетон'];top=bpy.data.materials['Обломки / пыльная поверхность плиты'];bar=bpy.data.materials['Сталь / ржавчина'];rng=random.Random(11)
def slab(label,points,y,depth,part):
 if part:points=[(x,y) for x,y in points]
 k=Kit();n=len(points);verts=[(x,-z,y) for x,z in points]+[(x,-z,y-depth) for x,z in points];k.add(verts,[tuple(reversed(range(n)))],top);k.add(verts,[tuple(range(n,2*n))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)],con)
 for i in range(9):
  a,b=points[i%len(points)];k.box(a+rng.uniform(-.12,.12),-b+rng.uniform(-.1,.1),y-depth*.72,.38,.045,.045,bar,i*.83)
 o=bpy.data.objects.new(label,k.mesh(label));col.objects.link(o)
# The office entrance is on the south façade. Leave a wide damaged sill on its outside.
q=F@Vector((0,-.51,.014));y=q.z;z=-q.y;x=q.x
slab('Выломанный балкон перед офисом',[(x-3.8,z-.35),(x+3.7,z-.35),(x+3.2,z+1.2),(x+2.65,z+2.6),(x-.66,z+3.10),(x-3.35,z+2.36),(x-4.0,z+.92)],y,.54,False)
# Existing prefabs are actual broken structures, not generic rectangular slabs.
with gzip.open(os.path.join(root,'assets/sky-blocks.json.gz'),'rt',encoding='utf8') as f:data=json.load(f)
old=data.get('routeCount',0)
if old:data['blocks']=data['blocks'][:-old]
route=[[6,3.7,38.5,-13.4,1.04,2.96,1.03,True],[7,7.05,37.65,-18,1.06,-.32,2.35,True]]
data['blocks']+=route;data['routeCount']=len(route);data['route']={'entry':[float(x),float(y),float(z+1.12)],'launch':[2.7,38.96,-7.75]}
with gzip.open(os.path.join(root,'assets/sky-blocks.json.gz'),'wt',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,separators=(',',':'))
from bpy_extras.io_utils import axis_conversion
sky=bpy.data.collections['16 / Летающие фрагменты зданий']
for i,x,y,z,k,turn,ph,anchor in route:
 m=next(o.data for o in sky.objects if o.name.split('.')[0]==data['meshes'][i]['name']);o=bpy.data.objects.new('Маршрут / '+data['meshes'][i]['name'],m);sky.objects.link(o);o.location=(x,-z,y);o.rotation_euler.z=turn;o.scale=(k,k,k)
print('Route office sill',data['route']);bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=p,compress=True)
