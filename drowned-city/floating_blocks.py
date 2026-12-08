import bpy,math,json,random,os,gzip
from mathutils import Vector
from interiors import Kit,mat
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def build(scene):
 rng=random.Random(621753)
 old=bpy.data.collections.get('16 / Летающие фрагменты зданий')
 if old:
  for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
  bpy.data.collections.remove(old)
 col=bpy.data.collections.new('16 / Летающие фрагменты зданий');scene.collection.children.link(col)
 concrete=bpy.data.materials['Бетон / слоновая кость'];rough=bpy.data.materials['Обломки / сколотый бетон'];top=bpy.data.materials['Обломки / пыльная поверхность плиты'];rebar=bpy.data.materials['Сталь / ржавчина'];soil=bpy.data.materials['Почва и щебень'];wood=bpy.data.materials['Интерьер / тёмное дерево'];metal=bpy.data.materials['Интерьер / крашеная сталь'];gl=bpy.data.materials['Стекло / 1'];monitor=bpy.data.materials['Интерьер / экран и пластик'];paper=bpy.data.materials['Интерьер / бумага и керамика'];leaf=[bpy.data.materials['Листва / '+str(i)] for i in range(5)];beacon=mat('Летающие обломки / свет аномалии',(.075,.56,.52),.43);p=beacon.node_tree.nodes.get('Principled BSDF');p.inputs['Emission Color'].default_value=(.12,.81,.64,1);p.inputs['Emission Strength'].default_value=1.3
 specs=[('Офисный угол',7.9,6.9),('Крыша с садом',9.2,7.6),('Лифтовая шахта',6.2,6.5),('Разрушенная лестница',7.2,6.8),('Плита с фасадом',8.7,5.2),('Мостовой пролёт',10.5,4.2),('Комната с балконом',7.9,6.0),('Скол бетона',3.55,3.15)]
 molds=[]
 def prism(k,points,z,h,M):
  n=len(points);v=[(x,y,z-h) for x,y in points]+[(x,y,z) for x,y in points];k.add(v,[tuple(range(n,n*2))],M);k.add(v,[tuple(reversed(range(n)))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)],rough)
 def rod(k,a,b,w,M):
  a,b=Vector(a),Vector(b);v=b-a;Q=v.to_track_quat('Z','Y');c=(a+b)*.5;k.add([c+Q@Vector((x*w/2,y*w/2,z*v.length/2)) for x,y,z in [(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],M)
 def bush(k,x,y,z,a,M):
  v=[(x+a,y,z),(x,y+a*.78,z),(x-a,y,z),(x,y-a*.78,z),(x+.1*a,y,z+a*.95),(x,y,z-a*.46)];k.add(v,[(j,(j+1)%4,4) for j in range(4)]+[(j,5,(j+1)%4) for j in range(4)],M)
 for i,(name,w,d) in enumerate(specs):
  k=Kit();outline=[(-.51,-.43),(-.28,-.53),(-.04,-.48),(.14,-.55),(.38,-.50),(.52,-.34),(.49,-.14),(.54,.07),(.50,.36),(.39,.51),(-.06,.5),(-.26,.57),(-.50,.42),(-.55,.19),(-.49,-.07)];outline=[(x*w,y*d) for x,y in outline];prism(k,outline,0,.30 if i==7 else .5,top)
  prism(k,[(x*.88,y*.87) for x,y in outline],-.47 if i!=7 else -.25,.15,rough)
  for j in range(12 if i!=7 else 4):
   x=rng.uniform(-.45,.45)*w;y=rng.choice((-1,1))*d*rng.uniform(.42,.51);sg=1 if y>0 else -1;z=-rng.uniform(.21,.50);end=(x+rng.uniform(-.24,.28),y+sg*rng.uniform(.22,.54),z-.13);rod(k,(x,y,z),end,.045,rebar);rod(k,end,(end[0]+.18,end[1]+sg*.19,end[2]-.21),.033,rebar)
  if i in (0,6):
   y=d*.43;k.box(0,y,.27,w*.87,.16,.54,concrete)
   for x in (-.43,-.23,0,.23,.43):k.box(x*w,y,1.4,.096,.14,2.65,metal)
   k.box(0,y,2.72,w*.88,.16,.13,concrete)
   for j in range(4):
    a=(-.43+j*.216)*w;b=a+w*.216;k.add([(a,y,.55),(b,y,.55),(b,y,1.29+(j%2)*1.2),(a+.13,y,.94)],[(0,1,2,3)],gl)
   for j in (-1,1):
    x=j*w*.25;yy=d*.27;k.box(x,yy,.72,1.2,.55,.08,wood)
    for a in (-.52,.52):k.box(x+a,yy,.36,.08,.46,.7,metal)
    k.box(x,yy+.14,.998,.43,.085,.37,monitor);k.box(x,yy+.15,.79,.14,.15,.06,metal);k.box(x+.44,yy-.12,.78,.19,.15,.03,paper)
   if i==6:
    k.box(-w*.42,-d*.08,.36,.63,1.7,.72,concrete);k.box(-w*.43,-d*.10,.79,.15,1.65,.08,metal)
  elif i==1:
   for x,y,length in [(-w*.28,d*.27,w*.33),(w*.24,d*.29,w*.34),(-w*.37,-d*.09,w*.15)]:
    k.box(x,y,.11,length,d*.24,.22,concrete);k.box(x,y,.24,length*.94,d*.213,.084,soil)
    for j in range(13):
     a=x+rng.uniform(-.45,.45)*length;b=y+rng.uniform(-.10,.10)*d;bush(k,a,b,.31,rng.uniform(.16,.47),rng.choice(leaf))
    k.box(x,y,.76,.14,.15,1.0,rebar)
    for j in range(6):bush(k,x+rng.uniform(-.54,.54),y+rng.uniform(-.49,.51),1.30+rng.uniform(-.19,.36),rng.uniform(.43,.76),rng.choice(leaf))
   k.box(.10,-d*.29,.36,1.3,.35,.10,wood);k.box(-.44,-d*.29,.17,.12,.24,.33,metal);k.box(.64,-d*.29,.17,.12,.24,.33,metal)
  elif i==2:
   x=w*.26;y=d*.25
   for a in (-.96,.96):k.box(x+a,y,1.75,.16,1.82,3.48,rough);rod(k,(x+a*.72,y+.51,-1.0),(x+a*.72,y+.51,3.57),.075,metal)
   k.box(x,y+.89,1.72,1.93,.19,3.43,concrete);k.box(x,y-.91,3.18,1.86,.19,.58,concrete)
   for a in (-.76,.75):k.box(x+a,y-.90,1.27,.18,.08,2.5,metal)
   k.box(x,y-.90,2.72,.42,.09,.09,beacon);k.box(x-.16,y+.18,-.67,1.4,1.18,.24,metal)
  elif i==3:
   for j in range(10):
    y=.22+j*.25;z=j*.152;k.box(w*.27,y,z+.07,1.42,.27,.19,concrete)
    if j%3==0:k.box(w*.27-.65,y,z+.48,.052,.064,.72,metal)
   rod(k,(w*.27-.65,.18,.83),(w*.27-.65,2.58,2.17),.052,metal)
   k.box(w*.32,d*.46,1.15,1.54,.13,2.27,rough)
  elif i==4:
   y=d*.43;k.box(-w*.09,y,.33,w*.75,.23,.64,concrete);k.box(-w*.16,y,2.33,w*.62,.18,.21,concrete)
   for j in range(4):
    x=(-.43+j*.21)*w;k.box(x,y,1.36,.15,.11,1.73,metal)
    k.add([(x,y,.68),(x+w*.205,y,.68),(x+w*.11,y,1.55+(j%2)*.45)],[(0,1,2)],gl)
  elif i==5:
   for sign in (-1,1):
    y=sign*d*.44
    for j in range(6):
     x=(j-2.5)*w*.144;k.box(x,y,.31,.078,.10,.62,metal)
     if j<5 and not (j==2 and sign<0):rod(k,(x,y,.59),(x+w*.144,y,.59),.075,metal)
    rod(k,(-w*.44,y,-.35),(w*.44,y,-.35),.25,rebar)
   for j in range(5):k.box((j-2)*w*.16,0,.012,.62,.069,.023,paper)
  for j in range(7 if i!=7 else 3):
   x=rng.uniform(-w*.42,w*.42);y=rng.uniform(d*.29,d*.44);s=rng.uniform(.08,.25);k.box(x,y,s*.34,s*1.9,s*.87,s*.69,rough,rng.random()*math.pi)
  if i!=7:k.box(0,-d*.46,.018,min(w*.25,1.4),.065,.035,beacon)
  molds.append(k.mesh('Воздушный блок / '+name))
 with open(os.path.join(ROOT,'assets','city-roofs.json')) as f:roofs=json.load(f)
 def safe(x,y,z,w):
  for r in roofs:
   bx,by,bz=r['base'];tx,ty,tz=r['roof'];a=(y-by)/max(1,ty-by)
   if not -.015<a<1.045:continue
   ox=bx+(tx-bx)*a;oz=bz+(tz-bz)*a;rad=max(r['size'])*.52+w*.43
   if (x-ox)**2+(z-oz)**2<rad*rad:return False
  return True
 placements=[]
 def try_add(i,x,y,z,scale,angle,anchor=False):
  if not safe(x,y,z,max(specs[i][1:])*scale):return False
  if any((x-p[1])**2+(y-p[2])**2*3+(z-p[3])**2<(4 if i==7 else 8)**2 for p in placements):return False
  placements.append((i,round(x,3),round(y,3),round(z,3),round(scale,3),round(angle,3),round(rng.uniform(0,math.tau),3),anchor));return True
 # One readable chain by the starting hotel, then staggered groups throughout the city.
 hotel=next(r for r in roofs if r['name']=='Разбитая гостиница');hx,hy,hz=hotel['roof']
 for i,(dx,dy,dz) in enumerate([(-12,.5,-17),(-19,2.9,-23),(-15,6.2,-30),(-7,6.0,-37),(12,2.7,-20),(15,6.0,-27),(22,8.5,-31)]):
  try_add(i%7,hx+dx,hy+dy,hz+dz,1+rng.random()*.22,rng.uniform(-1,1),True)
 for ix in range(6):
  for iz in range(7):
   x0=-222+ix*81;z0=27-iz*83;targets=[nn for nn in roofs if math.hypot(nn['roof'][0]-x0,nn['roof'][2]-z0)<112]
   if not targets:continue
   for j in range(2+(ix+iz)%3):
    for _ in range(42):
     x=x0+rng.uniform(-40,40);z=z0+rng.uniform(-42,42)
     candidates=sorted(targets,key=lambda r:math.hypot(r['roof'][0]-x,r['roof'][2]-z))[:4]
     if not candidates or math.hypot(candidates[0]['roof'][0]-x,candidates[0]['roof'][2]-z)>86:continue
     y=candidates[0]['roof'][1]+rng.uniform(-8,17) if j<2 else sum(r['roof'][1] for r in candidates)/len(candidates)+rng.uniform(3,23)
     i=(ix*3+iz+j*2)%7;scale=rng.uniform(.80,1.32) if j<2 else rng.uniform(.63,1.1)
     if try_add(i,x,max(8,y),z,scale,rng.uniform(-math.pi,math.pi)):break
 for i,x,y,z,scale,a,ph,anchor in placements:
  o=bpy.data.objects.new(specs[i][0],molds[i]);col.objects.link(o);o.location=(x,-z,y);o.rotation_euler.z=a;o.scale=(scale,scale,scale)
  if i!=7 and rng.random()<.38:
   try_add(7,x+rng.uniform(-7,7),y-rng.uniform(1.5,5),z+rng.uniform(-7,7),rng.uniform(.42,.75),a+.42)
 meshes=[]
 for i,m in enumerate(molds):
  m.calc_loop_triangles();groups={}
  for p in m.loop_triangles:groups.setdefault(m.polygons[p.polygon_index].material_index,[]).extend(p.vertices)
  verts=[];colors=[];idx=[]
  for mi,ids in groups.items():
   material=m.materials[mi];rgb=list(material.diffuse_color)[:3];rgb=[.13,.43,.41] if material==gl else rgb
   rg=[round(min(1,max(0,x))*255) for x in rgb];mp={}
   for iv in ids:
    if iv not in mp:
     v=m.vertices[iv].co;mp[iv]=len(verts)//3;verts.extend([round(v.x,3),round(v.z,3),round(-v.y,3)]);colors.extend(rg)
    idx.append(mp[iv])
  meshes.append({'name':specs[i][0],'w':specs[i][1],'d':specs[i][2],'p':verts,'c':colors,'i':idx})
 with gzip.open(os.path.join(ROOT,'assets','sky-blocks.json.gz'),'wt',encoding='utf-8',compresslevel=6) as f:json.dump({'meshes':meshes,'blocks':placements},f,ensure_ascii=False,separators=(',',':'))
 print('FLOATING BLOCKS:',len(placements),'built from',len(specs),'distinct meshes',flush=True)
