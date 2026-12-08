import bpy,math,random
from collections import defaultdict
from mathutils import Vector,Matrix
from interiors import Kit,key_for

def cut_geometry(obj,xf,planes,bounds):
 mesh=obj.data;n=len(mesh.vertices)
 if not n:return False
 minx,maxx,near,far,lo,hi=bounds
 corners=[xf@Vector(p) for p in obj.bound_box]
 if any(max(p[k] for p in corners)<a or min(p[k] for p in corners)>b for k,a,b in ((0,minx,maxx),(1,near,far),(2,lo,hi))):return False
 v=[xf@v.co for v in mesh.vertices];out=[];extras=[];mm=[];smooth=[];changed=False
 def half(poly,n,d):
  inside=[];outside=[];a=poly[-1];va=n.dot(a)-d
  for b in poly:
   vb=n.dot(b)-d
   if (va>1e-7)!=(vb>1e-7):
    p=a.lerp(b,va/(va-vb));inside.append(p);outside.append(p)
   (outside if vb>1e-7 else inside).append(b);a,va=b,vb
  return inside,outside
 for p in mesh.polygons:
  inds=tuple(p.vertices);q=[v[i] for i in inds]
  if any(max(s[k] for s in q)<a or min(s[k] for s in q)>b for k,a,b in ((0,minx,maxx),(1,near,far),(2,lo,hi))) or any(all(n.dot(t)>d+1e-7 for t in q) for n,d in planes):
   out.append(inds);mm.append(p.material_index);smooth.append(p.use_smooth);continue
  changed=True
  for norm,D in planes:
   q,outer=half(q,norm,D)
   if len(outer)>=3:
    ix=n+len(extras);extras.extend(outer);out.append(tuple(range(ix,ix+len(outer))));mm.append(p.material_index);smooth.append(p.use_smooth)
   if len(q)<3:break
 if not changed:return False
 iv=xf.inverted();coords=[vert.co.copy() for vert in mesh.vertices]+[iv@p for p in extras];used=sorted({i for f in out for i in f});ids={i:k for k,i in enumerate(used)};m=bpy.data.meshes.new(mesh.name[:40]+' / пробоина');m.from_pydata([coords[i] for i in used],[],[tuple(ids[i] for i in f) for f in out]);m.update()
 for mat in mesh.materials:m.materials.append(mat)
 m.polygons.foreach_set('material_index',mm);m.polygons.foreach_set('use_smooth',smooth);obj.data=m;return True

def breaches(scene,edge=False):
 if edge:
  old=bpy.data.collections.get('14 / Пробоины, сколы и обломки')
  if old:
   for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
   bpy.data.collections.remove(old)
 collection=bpy.data.collections.new('14 / Обвалы на рёбрах' if edge else '14 / Пробоины, сколы и обломки');scene.collection.children.link(collection)
 interior=bpy.data.collections['13 / Интерьеры всех зданий'];exteriors=defaultdict(list);exclude=set(o for c in interior.children for o in c.objects)
 for o in scene.objects:
  if o not in exclude and (k:=key_for(o)):exteriors[k].append(o)
 stone=[bpy.data.materials.get('Интерьер / бетон этажей'),bpy.data.materials.get('Бетон / серый'),bpy.data.materials.get('Бетон / тёплый')];rust=bpy.data.materials.get('Сталь / ржавчина');r=random.Random(7114);done=[];n_mesh=0
 targets=[('Башня у края',.33,.02,2.05),('Разбитая гостиница',.57,-.10,1.56),('Соседний корпус',.66,.09,1.65),('Сад над каналом',.34,-.04,1.39),('Светлый корпус',.59,-.05,1.8),('Небоскрёб 02',.46,.11,2.0),('Небоскрёб 04',.33,.05,2.9),('Небоскрёб 07',.48,-.14,2.4),('Небоскрёб 09',.55,.11,1.92),('Небоскрёб 11',.37,-.13,2.03),('Центральный корпус 01',.45,.06,1.43),('Центральный корпус 04',.51,-.09,1.48),('Корпус в отмеченной зоне 02',.50,.04,1.55)]
 scene.view_layers[0].update()
 for label,frac,sx,rz in targets:
  intcol=next((c for c in interior.children if c.name==label or c.name.startswith(label+'.')),None)
  if not intcol or label not in exteriors:continue
  fs=[o for o in intcol.objects if (m:=o.name[len(label):].split(' / ')) and len(m)>2 and m[1].isdigit()];first=next((o for o in fs if ' / 01 / ' in o.name),None)
  if not first:continue
  W=first.matrix_world.copy();zmid=max(2.3,len(fs)*frac);rx=.225 if label.startswith('Небоскрёб') else .265;far=-.26
  if edge:
   sx=.48;rx=.205 if label.startswith('Небоскрёб') else .225;far=-.24
   zmid=max(2.15,min(len(fs)-1.25,zmid+(rz*.72 if len(done)%2==0 else -rz*.57)))
  # The irregular silhouette cuts into the front façade and through the slab ends.
  outline=[]
  for i in range(9):
   t=i*2*math.pi/9;f=r.uniform(.88,1.10);outline.append((sx+math.cos(t)*rx*f,zmid+math.sin(t)*rz*f))
  p=[(Vector((0,-1,0)),.84),(Vector((0,1,0)),far)]
  for (x,z),(xx,zz) in zip(outline,outline[1:]+outline[:1]):
   norm=Vector((zz-z,0,-(xx-x))).normalized();p.append((norm,norm.dot(Vector((x,0,z)))))
  bounds=(min(x for x,z in outline),max(x for x,z in outline),-.84,far,min(z for x,z in outline),max(z for x,z in outline));inv=W.inverted();hits=0
  for o in exteriors[label]+fs:
   if cut_geometry(o,inv@o.matrix_world,p,bounds):hits+=1
  if not hits:continue
  n_mesh+=hits;done.append((label,W,sx,zmid));kit=Kit()
  def rod(a,b,w,d,m):
   a,b=Vector(a),Vector(b);delta=b-a;ori=delta.to_track_quat('Z','Y');center=(a+b)/2;kit.add([tuple(center+ori@Vector((i*w/2,j*d/2,k*delta.length/2))) for i,j,k in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],m)
  def chunk(x,y,z,w,d,h):
   k=[(x-w,y-d,z-h),(x+w,y-d*.52,z-h*.69),(x+w*.64,y+d,z-h*.88),(x-w*.53,y+d*.72,z-h),(x+r.uniform(-.48,.48)*w,y+d*.17,z+h)];kit.add(k,[(3,2,1,0),(0,1,4),(1,2,4),(2,3,4),(3,0,4)],r.choice(stone))
  for (x,z),(xx,zz) in zip(outline,outline[1:]+outline[:1]):
   for j in range(4):
    t=r.uniform(.04,.96);a=x+(xx-x)*t;b=z+(zz-z)*t
    if edge and a>.51:continue
    chunk(a,r.uniform(-.515,-.465),b,r.uniform(.007,.027),r.uniform(.012,.035),r.uniform(.035,.15))
    if j%2==0:
     v=Vector((a,-.51,b));tip=v.lerp(Vector((sx,-.55,zmid)),r.uniform(.17,.35));tip.z-=r.uniform(.015,.21);rod(v,tip,.005,.008,rust);rod(tip,tip+Vector((r.uniform(-.027,.026),-.02,-.12)),.004,.006,rust)
  zfloor=math.floor(zmid-rz)-.014
  for j in range(8 if edge else 24):
   x=sx+r.uniform(-rx,rx);chunk(x,r.uniform(-.51,-.36),zfloor+r.uniform(.02,.09),r.uniform(.009,.032),r.uniform(.013,.052),r.uniform(.025,.13))
  for j in range(5):
   x=sx+r.uniform(-rx*.9,rx*.9);chunk(x,r.uniform(-.59,-.51),zfloor-r.uniform(.15,.65),r.uniform(.018,.054),r.uniform(.025,.075),r.uniform(.073,.17))
  obj=bpy.data.objects.new(label+' / выломанный бетон и оголённая арматура',kit.mesh(label+' / обломки кромки'));collection.objects.link(obj);obj.matrix_world=W
  if edge:
   # Detached fragments drift outside the torn corner; large slabs break the water surface below.
   kit=Kit();large_air=len(done)%3!=0
   for j in range(9 if large_air else 3):
    xx=sx+r.uniform(.115,.42);yy=r.uniform(-.77,-.48);zz=zmid+r.uniform(-2.35,.76);w=r.uniform(.025,.065);d=r.uniform(.032,.085);h=r.uniform(.075,.25)
    if j==0:w,d,h=.085,.111,.33
    chunk(xx,yy,zz,w,d,h)
    if j<5:
     for t in range(2):
      a=(xx+(t-.5)*w,yy-d*.56,zz);b=(xx+w*(1.1+t*.24),yy-d*1.1,zz-r.uniform(.16,.41));rod(a,b,.0035,.005,rust)
   obj=bpy.data.objects.new(label+' / парящие плиты',kit.mesh(label+' / парящие плиты'));collection.objects.link(obj);obj.matrix_world=W
   # Use world-height coordinates, so chunks actually cross the waterline on leaning towers.
   root=W@Vector((.52,-.47,0));kit=Kit()
   for j in range(9):
    xx=root.x+r.uniform(1,12);yy=root.y-r.uniform(1,10);zz=r.uniform(-.8,.05);w=r.uniform(.48,1.5);d=r.uniform(.42,1.42);h=r.uniform(.56,1.94)
    if j==0:w,d,h=2.,1.5,2.65
    chunk(xx,yy,zz,w,d,h)
    if j<3:
     for t in range(2):
      a=(xx+(t-.5)*w,yy,zz+h*.4);b=(xx+w*(.32+t*.37),yy-d*.9,zz+h*1.2);rod(a,b,.045,.058,rust)
   obj=bpy.data.objects.new(label+' / обломки над водой',kit.mesh(label+' / обломки над водой'));collection.objects.link(obj)
 print('Пробоины:',len(done),'зданий;',n_mesh,'сеток разрезано',flush=True)
 for lbl,W,sx,z in done:
  if lbl not in ('Башня у края','Небоскрёб 04'):continue
  d=bpy.data.cameras.new('Крупный план / '+lbl);o=bpy.data.objects.new(d.name,d);collection.objects.link(o);target=W@Vector((sx+(.09 if edge else 0),-.53,z-.28));front=(W.to_3x3()@Vector((.89 if edge else .45,-1,0))).normalized();o.location=target+front*(39 if edge else 30)+Vector((0,0,7));o.rotation_euler=(target-o.location).to_track_quat('-Z','Y').to_euler();d.lens=46;d.clip_end=1300
 return len(done)
