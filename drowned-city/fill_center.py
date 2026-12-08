import bpy,random,math,re
from collections import defaultdict
from mathutils import Matrix,Vector

def fill_center(scene):
 label='11 / Плотный центральный квартал'
 old=bpy.data.collections.get(label)
 if old:
  for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
  bpy.data.collections.remove(old)
 collection=bpy.data.collections.new(label);scene.collection.children.link(collection)
 sources=('Разбитая гостиница','Соседний корпус','Сад над каналом','Техникум','Квартал B','Старый торговый центр','Корпус на протоке','Низкая пристань')
 g=defaultdict(list);scene.view_layers[0].update()
 for o in scene.objects:
  if o.type!='MESH' or 'обломки' in o.name:continue
  m=re.match(r'^(Сектор \d+\.\d+ / \d+) / ',o.name);key=m[1] if m else o.name.split(' / ',1)[0]
  if m or key in sources or key.startswith(('Заросший корпус','Небоскрёб')):g[key].append(o)
 def extent(objects):
  pts=[]
  for o in objects:
   for v in o.data.vertices:
    q=o.matrix_world@v.co
    if q.z<34:pts.append(q)
  return [((min(v[k] for v in pts)+max(v[k] for v in pts))/2,(max(v[k] for v in pts)-min(v[k] for v in pts))/2) for k in (0,1)]
 bounds={k:extent(v) for k,v in g.items()};busy=[(x,y,rx,ry) for ((x,rx),(y,ry)) in bounds.values()];rng=random.Random(735);n=0
 for cx,cy in [(-30,107),(19,123),(-69,153),(57,156),(-27,169),(26,185),(-62,204),(59,223),(-30,235),(17,245),(-59,268),(50,273),(-22,288),(18,306)]:
  key=sources[n%len(sources)];src=g[key];(ox,rx),(oy,ry)=bounds[key];scale=rng.uniform(.76,1.13);ang=rng.uniform(-.32,.32);w=(abs(math.cos(ang))*rx+abs(math.sin(ang))*ry)*scale;d=(abs(math.sin(ang))*rx+abs(math.cos(ang))*ry)*scale;best=None
  for _ in range(620):
   x=cx+rng.uniform(-27,27);y=cy+rng.uniform(-24,24)
   if abs(x-11*math.sin(y/55))<6+w:continue
   gap=min(max(abs(x-a)-w-aw,abs(y-b)-d-ad) for a,b,aw,ad in busy)
   if gap<2.2:continue
   score=min(gap,6)*1.1-math.hypot(cx-x,cy-y)*.23+rng.uniform(0,2.4)
   if best is None or score>best[0]:best=score,x,y
  if best is None:continue
  _,x,y=best;busy.append((x,y,w,d));n+=1
  xf=Matrix.Translation((x,y,rng.uniform(-2.4,-.1)))@Matrix.Rotation(ang,4,'Z')@Matrix.Diagonal((scale,scale,rng.uniform(.84,1.25),1))@Matrix.Translation((-ox,-oy,0))
  for o in src:
   new=bpy.data.objects.new(f'Центральный корпус {n:02} / {o.data.materials[0].name}',o.data);collection.objects.link(new);new.matrix_world=xf@o.matrix_world
 print('Добавлено зданий в центр:',n,flush=True)
