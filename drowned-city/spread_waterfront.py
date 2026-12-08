import bpy, math, random, re
from collections import defaultdict
from mathutils import Matrix, Vector
TYPES=('Разбитая гостиница','Соседний корпус','Сад над каналом','Техникум','Квартал B','Низкая пристань','Старый торговый центр','Корпус на протоке','Светлый корпус','Сорванный цоколь','Накренившийся отель','Затонувшие офисы')
def add_waterfront(scene):
 name='10 / Заросшие кварталы по всему городу'
 old=bpy.data.collections.get(name)
 if old:
  for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
  bpy.data.collections.remove(old)
 c=bpy.data.collections.new(name);scene.collection.children.link(c);g=defaultdict(list)
 for o in scene.objects:
  if o.type!='MESH':continue
  key=o.name.split(' / ',1)[0];m=re.match(r'^(Сектор \d+\.\d+ / \d+) / ',o.name)
  if m:key=m[1]
  if key in TYPES or m or key.startswith('Небоскрёб '):
   if 'обломки' not in o.name:g[key].append(o)
 def bounds(objs):
  corners=[o.matrix_world@Vector(co) for o in objs for co in o.bound_box];return tuple((min(v[i] for v in corners),max(v[i] for v in corners)) for i in range(3))
 scene.view_layers[0].update();b={k:bounds(v) for k,v in g.items()};rng=random.Random(39251)
 busy=[((a[0]+a[1])/2,(b_[0]+b_[1])/2,min(28,math.hypot(a[1]-a[0],b_[1]-b_[0])/2)) for a,b_,_ in b.values()];n=0
 for iy in range(4):
  for ix in range(5):
   key=TYPES[(iy*5+ix)%len(TYPES)];src=g[key];(xa,xb),(ya,yb),_=b[key];origin=Vector(((xa+xb)/2,(ya+yb)/2,0));scale=rng.uniform(.73,1.13);rad=math.hypot(xb-xa,yb-ya)*.5*scale;best=None
   for _ in range(390):
    x=-156+ix*62+rng.uniform(-27,27);y=92+iy*92+rng.uniform(-39,39)
    if ((x-2)/184)**2+((y-224)/217)**2>1:continue
    gap=min(math.hypot(x-a,y-b_)-rr for a,b_,rr in busy)-rad
    if gap<3:continue
    val=gap+rng.uniform(-5,5)
    if best is None or val>best[0]:best=val,x,y
   if best is None:continue
   _,x,y=best;busy.append((x,y,rad));n+=1
   turn=Matrix.Rotation(rng.uniform(-.64,.64),4,'Z')@Matrix.Rotation(rng.uniform(-.09,.09),4,'Y');xf=Matrix.Translation((x,y,rng.uniform(-3,0)))@turn@Matrix.Scale(scale,4)@Matrix.Translation(-origin)
   for o in src:
    new=bpy.data.objects.new(f'Заросший корпус {n:02} / {o.data.materials[0].name}',o.data);c.objects.link(new);new.matrix_world=xf@o.matrix_world
 print('Добавлено корпусов с растительностью и руинами:',n,flush=True)
