import bpy,random,math,re
from collections import defaultdict
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix,Vector

def fill_marked(scene):
 label='12 / Застройка отмеченной полосы';old=bpy.data.collections.get(label)
 if old:
  for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
  bpy.data.collections.remove(old)
 c=bpy.data.collections.new(label);scene.collection.children.link(c)
 sources=('Техникум','Сад над каналом','Старый торговый центр','Разбитая гостиница','Низкая пристань','Корпус на протоке','Квартал B','Соседний корпус')
 g=defaultdict(list)
 for o in scene.objects:
  if o.type!='MESH' or 'обломки' in o.name:continue
  m=re.match(r'^(Сектор \d+\.\d+ / \d+) / ',o.name);key=m[1] if m else o.name.split(' / ',1)[0]
  if m or key in sources or key.startswith(('Небоскрёб','Заросший корпус','Центральный корпус')):g[key].append(o)
 scene.view_layers[0].update();points={}
 for k,objs in g.items():points[k]=[o.matrix_world@v.co for o in objs for v in o.data.vertices]
 def bound(pts):
  return min(p.x for p in pts),max(p.x for p in pts),min(p.y for p in pts),max(p.y for p in pts)
 def intersects(b,q,pad):return b[0]<q[1]+pad and b[1]>q[0]-pad and b[2]<q[3]+pad and b[3]>q[2]-pad
 tiers={k:[bound(slice_) if (slice_:=[p for p in v if lo-2<=p.z<=hi+2]) else None for lo,hi in [(-10,9),(9,21),(21,36),(36,60)]] for k,v in points.items()};busy=list(tiers.values());rng=random.Random(10021)
 targets=[(375,306),(397,283),(417,260),(439,237),(459,211),(480,193),(501,166),(530,143),(511,196)]
 n=0
 for ii,(px,py) in enumerate(targets):
  key=sources[ii%len(sources)];v=points[key];a,b,d,e=bound(v);ox=(a+b)/2;oy=(d+e)/2;h=max(p.z for p in v);sc=rng.uniform(.72,.87);sz=rng.uniform(.86,1.17);yaw=rng.uniform(-.42,.42);w=((b-a)*abs(math.cos(yaw))+(e-d)*abs(math.sin(yaw)))*sc*.5;dd=((b-a)*abs(math.sin(yaw))+(e-d)*abs(math.cos(yaw)))*sc*.5;top=h*sz-1.3;best=None
  for it in range(12000):
   x=rng.uniform(-100,105);y=rng.uniform(87,378);p=world_to_camera_view(scene,scene.camera,Vector((x,y,top)));err=math.hypot(p.x*878-px,(1-p.y)*527-py)
   if err>24 or (best and err>=best[0]):continue
   bb=x-w,x+w,y-dd,y+dd
   if any(intersects(bb,ob,1.5) for levels in busy for idx,ob in enumerate(levels) if ob and (-10,9,21,36)[idx]<top):continue
   best=err,x,y,bb
  if not best:continue
  _,x,y,bb=best;busy.append([bb if z<top else None for z in (-10,9,21,36)]);n+=1
  xf=Matrix.Translation((x,y,-1.3))@Matrix.Rotation(yaw,4,'Z')@Matrix.Diagonal((sc,sc,sz,1))@Matrix.Translation((-ox,-oy,0))
  for o in g[key]:
   new=bpy.data.objects.new(f'Корпус в отмеченной зоне {n:02} / {o.data.materials[0].name}',o.data);c.objects.link(new);new.matrix_world=xf@o.matrix_world
 print('Добавлено в отмеченной зоне:',n,flush=True)
