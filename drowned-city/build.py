import bpy, math, random, os, sys
from mathutils import Vector, Matrix
from mathutils.noise import noise_vector
from collections import defaultdict
from foreground_offsets import OFFSETS
from scatter_buildings import scatter
from spread_waterfront import add_waterfront
from fill_center import fill_center
os.chdir(os.path.dirname(os.path.abspath(__file__)));r=random.Random(79231)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene

def mat(name,c,rough=.8,variation=None,bump=0,metal=0):
 m=bpy.data.materials.new(name);m.diffuse_color=(*c,1);m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal
 if variation or bump:
  tex=n.new('ShaderNodeTexCoord');tex.label='Мировой масштаб';noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=1.3;noise.inputs['Detail'].default_value=4.;l.new(tex.outputs['Object'],noise.inputs['Vector']);
  if variation:
   ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].position=.23;ramp.color_ramp.elements[0].color=(*variation,1);ramp.color_ramp.elements[1].position=.79;ramp.color_ramp.elements[1].color=(*c,1);l.new(noise.outputs['Fac'],ramp.inputs[0]);l.new(ramp.outputs[0],p.inputs['Base Color'])
  if bump:
   micro=n.new('ShaderNodeTexNoise');micro.inputs['Scale'].default_value=19;l.new(tex.outputs['Object'],micro.inputs['Vector']);bn=n.new('ShaderNodeBump');bn.inputs['Strength'].default_value=bump;bn.inputs['Distance'].default_value=.09;l.new(micro.outputs['Fac'],bn.inputs['Height']);l.new(bn.outputs[0],p.inputs['Normal'])
 return m
stone=[mat('Бетон / '+n,c,variation=v,bump=.27) for n,c,v in [('слоновая кость',(.69,.64,.47),(.24,.3,.25)),('тёплый',(.74,.68,.52),(.37,.38,.29)),('холодный',(.49,.61,.57),(.18,.28,.25)),('пыльный',(.61,.57,.42),(.28,.30,.21)),('серый',(.52,.54,.46),(.21,.27,.22))]]
glass=[mat('Стекло / '+str(i),c,.23,metal=.28) for i,c in enumerate([(.027,.079,.084),(.051,.133,.143),(.084,.18,.17),(.018,.037,.044),(.19,.28,.26)])]
trim=mat('Алюминий / выветренный',(.32,.42,.38),.57,variation=(.13,.19,.16),bump=.19,metal=.24)
rust=mat('Сталь / ржавчина',(.29,.134,.065),variation=(.085,.059,.045),bump=.36)
soil=mat('Почва и щебень',(.22,.24,.15),variation=(.066,.08,.046),bump=.48)
asphalt=mat('Битум',(.24,.30,.27),variation=(.11,.15,.14),bump=.48)
leaves=[mat('Листва / '+str(i),c,variation=tuple(x*.32 for x in c),bump=.18) for i,c in enumerate([(.055,.24,.075),(.09,.34,.07),(.16,.41,.10),(.26,.45,.095),(.027,.145,.055)])]
clouds=[mat('Туман / '+str(i),c) for i,c in enumerate([(.68,.83,.78),(.8,.89,.81),(.90,.93,.83)])]
water=mat('Каналы / бирюзовая вода',(.10,.69,.62),.24,variation=(.007,.10,.145),metal=.12)
n=water.node_tree.nodes;l=water.node_tree.links;p=n.get('Principled BSDF');p.inputs['Coat Weight'].default_value=.33
coord=n.new('ShaderNodeTexCoord'); wave=n.new('ShaderNodeTexNoise');wave.inputs['Scale'].default_value=2.4;wave.inputs['Detail'].default_value=5.;l.new(coord.outputs['Object'],wave.inputs['Vector']);bn=n.new('ShaderNodeBump');bn.inputs['Strength'].default_value=.55;bn.inputs['Distance'].default_value=.3;l.new(wave.outputs['Fac'],bn.inputs['Height']);l.new(bn.outputs['Normal'],p.inputs['Normal']);ramp=next(x for x in n if x.type=='VALTORGB');ramp.color_ramp.elements.new(.64).color=(.19,.78,.68,1);ramp.color_ramp.elements.new(.74).color=(.58,.95,.81,1);noise=next(x for x in n if x.type=='TEX_NOISE');noise.inputs['Scale'].default_value=.103
foam=mat('Пена',(.50,.83,.76),.43)

def coll(name):
 c=bpy.data.collections.new(name);S.collection.children.link(c);return c
arch=coll('01 / Архитектура'); veg=coll('02 / Крыши и растительность'); canal=coll('03 / Вода и обломки'); studio=coll('05 / Камеры и свет')
B={}; C=None; tag=''
faces=[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
unit=[(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)]
def add(m,v,f):
 key=(C,tag,m)
 if key not in B:B[key]=([],[])
 a,b=B[key];i=len(a);a.extend(v);b.extend(tuple(i+j for j in face) for face in f)
def box(m,x,y,z,w,d,h,a=0):
 co,si=math.cos(a),math.sin(a);add(m,[(x+u*w*.5*co-v*d*.5*si,y+u*w*.5*si+v*d*.5*co,z+t*h*.5) for u,v,t in unit],faces)
phi=(1+math.sqrt(5))/2
iv=[Vector(v).normalized() for v in [(-1,phi,0),(1,phi,0),(-1,-phi,0),(1,-phi,0),(0,-1,phi),(0,1,phi),(0,-1,-phi),(0,1,-phi),(phi,0,-1),(phi,0,1),(-phi,0,-1),(-phi,0,1)]]
it=[(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),(3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
def subdiv(v,f):
 v=list(v);cache={};out=[]
 def mid(a,b):
  k=tuple(sorted((a,b)))
  if k not in cache:cache[k]=len(v);v.append((v[a]+v[b]).normalized())
  return cache[k]
 for a,b,c in f:
  d,e,g=mid(a,b),mid(b,c),mid(c,a);out.extend([(a,d,g),(b,e,d),(c,g,e),(d,e,g)])
 return v,out
iv2,it2=subdiv(iv,it);iv3,it3=subdiv(iv2,it2)
def blob(m,x,y,z,sx,sy,sz,detail=1):
 v,f=[(iv,it),(iv2,it2),(iv3,it3)][detail];a=r.random()*6.28;co,si=math.cos(a),math.sin(a);j=r.random()*50
 points=[]
 for p in v:
  q=1+noise_vector(p*3+Vector((j,j,j)))[0]*.23;u,vv,t=p*q;points.append((x+(u*co-vv*si)*sx,y+(u*si+vv*co)*sy,z+t*sz))
 add(m,points,f)
def tree(x,y,z,k):
 box(rust,x,y,z+k*.57,k*.15,k*.15,k*1.15)
 for i in range(11):
  a=r.random()*6.28;d=r.random()**.55*k*.98;blob(r.choice(leaves),x+math.cos(a)*d,y+math.sin(a)*d,z+k*(.86+r.random()*.96)-d*.27,k*r.uniform(.36,.65),k*r.uniform(.36,.65),k*r.uniform(.32,.60),1)

buildings=[]
def building(name,x,y,w,d,h,style=0,damage=0):
 global C,tag
 buildings.append(name);far=name.startswith("Сектор");C=arch;tag=name;fmax=round(h/3.15);step=h/fmax;wall=stone[style%len(stone)];band=stone[(style+1)%len(stone)]
 box(wall,x,y,(h-8)/2,w-.30,d-.30,h+8)
 for f in range(fmax):
  z=(f+.5)*step
  if style==0 or style==4:box(band,x,y,z-step*.34,w+.66,d+.66,step*.32)
  else:box(band,x,y,z-step*.49,w+.17,d+.17,.18)
  for axis in range(4):
   sign=1 if axis%2 else -1;wide=axis<2;span=w if wide else d;dep=d if wide else w;n=max(3,round(span/(3.7 if far else 3.3 if h>100 else 2.55 if style==2 else 2.25)));pitch=span/n
   def plate(m,u,zz,ww,hh,offset=.02,th=.14):
    if wide:box(m,x+u,y+sign*(dep/2+offset),zz,ww,th,hh)
    else:box(m,x+sign*(dep/2+offset),y+u,zz,th,ww,hh)
   for j in range(n):
    u=(j+.5)*pitch-span/2;broken=r.random()<.06+damage*.15
    plate(stone[(style+r.randrange(3))%5],u,z+step*.38,pitch*.97,step*.19,.015,.18)
    if broken:plate(glass[3],u,z+.09,pitch*.90,step*.70,.025,.11)
    else:
     plate(r.choice(glass),u,z+.12,pitch*(.94 if style in (0,2,4) else .72),step*(.64 if style==2 else .52),.035,.11)
     if h<100 or j%3==0:plate(trim,u,z+.12,.062,step*.51,.12,.07)
    if style in (1,3,5) and (h<100 or j%2==0):plate(band,u-pitch*.49,z,.20,step,.08,.26)
    if r.random()<.075:plate(trim,u+.23,z-step*.23,.52,.37,.27,.39)
  if not far and f>1 and f<fmax-1 and r.random()<(.055 if h>100 else .22):
   for _ in range(3):
    ux=r.uniform(-w*.42,w*.42); uy=r.uniform(-d*.42,d*.42);side=r.randrange(4);xx=x+ux if side<2 else x+(-1 if side==2 else 1)*w/2;yy=y+uy if side>=2 else y+(-1 if side==0 else 1)*d/2
    C=veg
    for q in range(r.randint(4,9)):blob(r.choice(leaves),xx+r.uniform(-.5,.5),yy+r.uniform(-.5,.5),z-q*.52,r.uniform(.3,.95),r.uniform(.3,.95),r.uniform(.42,1.),0)
    C=arch
 box(asphalt,x,y,h+.04,w,d,.25)
 for side in [-1,1]:
  for j in range(round(w/1.8)):
   if r.random()>damage*.5:box(wall,x-w/2+(j+.5)*w/round(w/1.8),y+side*d*.493,h+.5,w/round(w/1.8)*.99,.26,r.uniform(.53,.92))
  for j in range(round(d/1.8)):
   if r.random()>damage*.5:box(wall,x+side*w*.493,y-d/2+(j+.5)*d/round(d/1.8),h+.52,.26,d/round(d/1.8)*.99,r.uniform(.52,.94))
 for _ in range(r.randint(3,7)):
  xx=x+r.uniform(-.36,.36)*w;yy=y+r.uniform(-.36,.36)*d;ww,dd,hh=r.uniform(.85,3.6),r.uniform(.8,2.8),r.uniform(.49,2.1)
  box(r.choice(stone),xx,yy,h+.22+hh/2,ww,dd,hh);box(trim,xx,yy,h+.25+hh,ww+.13,dd+.15,.14)
  for j in range(5):box(glass[3],xx+(j-2)*ww*.151,yy,h+.33+hh,.06,dd*.69,.04)
 if damage>.4:
  for _ in range(round(60*damage)):
   xx=x+r.uniform(-.43,.43)*w;yy=y+r.uniform(-.44,.44)*d;size=r.uniform(.19,.79);blob(r.choice(stone),xx,yy,h+.18,size,size*.77,size*.49,0)
  for _ in range(5):
   side=r.choice((-1,1));xx=x+r.uniform(-.42,.42)*w;yy=y+side*d*.43;a=r.uniform(-.8,.8); ww,dd=r.uniform(1.4,3.2),r.uniform(.9,2.2)
   v=[(xx-ww,yy-dd,h+.11),(xx+ww,yy-dd*.5,h+.23),(xx+ww*.55,yy+dd,h+.60),(xx-ww*.63,yy+dd*.66,h+.12),(xx+a,yy,h+r.uniform(1.1,2.4))]
   add(r.choice(stone),v,[(0,1,4),(1,2,4),(2,3,4),(3,0,4),(3,2,1,0)])
  for _ in range(7):
   xx=x+r.uniform(-.37,.37)*w;yy=y+r.uniform(-.36,.36)*d;a=r.uniform(-1,1);box(wall,xx,yy,h+.68,r.uniform(2,5),r.uniform(.6,1.5),r.uniform(.31,1.02),a);box(rust,xx,yy,h+1.05,r.uniform(2,5),.06,.08,a)
 C=veg
 for _ in range(2 if far else r.randint(7,13) if damage>.4 else r.randint(4,8)):
  xx=x+r.uniform(-.43,.43)*w;yy=y+r.uniform(-.42,.42)*d;k=r.uniform(.6,1.75);box(soil,xx,yy,h+.19,k*1.8,k*1.6,.23);tree(xx,yy,h+.23,k)
 for _ in range(14):blob(r.choice(leaves),x+r.uniform(-.47,.47)*w,y+r.uniform(-.47,.47)*d,h+.24,r.uniform(.3,1.5),r.uniform(.3,1.5),r.uniform(.21,.4),0)

front=[('Башня у края',-29,-7,22,25,65,0,.12),('Разбитая гостиница',3,1,21,18,31,2,.88),('Соседний корпус',7,26,20,20,41,3,.74),('Сад над каналом',34,15,16,16,29,1,.55),('Техникум',29,-18,16,14,14,4,.62),('Квартал B',48,8,17,19,24,2,.53),('Корпус на протоке',-17,18,12,19,27,3,.53),('Решётчатая башня',-24,44,19,26,70,1,.18),('Ступенчатая высотка',4,55,24,25,75,4,.22),('Башня над парком',35,49,20,23,69,2,.20),('Светлый корпус',56,39,19,22,43,0,.42),('Низкая пристань',51,-13,17,16,17,3,.5),('Старый торговый центр',-3,-32,22,14,10,0,.62)]
for args in front:building(*args)
C=canal;tag='Каналы';box(water,0,25,-.46,490,490,.88)
for _ in range(310):
 x=r.uniform(-52,68);y=r.uniform(-41,68)
 if any(abs(x-a)<w/2+.4 and abs(y-b)<d/2+.4 for _,a,b,w,d,*_ in front):continue
 if r.random()<.51:box(foam,x,y,.004,r.uniform(.14,1.33),r.uniform(.035,.13),.02,r.uniform(-1,1))
 else:
  k=r.uniform(.14,.67);blob(r.choice(stone),x,y,.04,k,k*.62,k*.3,0)
# New district: collapsed interchange and towers knocked off their foundations.
ruins=coll('06 / Накренившиеся башни и развязка')
for args in [('Накренившийся отель',51,-15,16,17,29,2,.88),('Падающий корпус',-49,10,17,20,39,3,.92),('Затонувшие офисы',69,12,17,20,20,1,.91),('Башня у развязки',62,42,16,19,43,4,.66),('Сорванный цоколь',-44,-26,17,15,12,2,.91)]:building(*args)
for name,origin,angles in [('Накренившийся отель',(51,-15,-2),(.12,-.35,.11)),('Падающий корпус',(-49,10,-3),(-.10,.29,-.17)),('Затонувшие офисы',(69,12,-4),(.51,-.45,.22)),('Башня у развязки',(62,42,-1),(-.13,.19,.13)),('Сорванный цоколь',(-44,-26,-1),(.37,-.19,-.23))]:
 rot=Matrix.Rotation(angles[2],3,'Z')@Matrix.Rotation(angles[1],3,'Y')@Matrix.Rotation(angles[0],3,'X');p=Vector(origin)
 for key in list(B):
  c,k,m=key
  if k==name:
   v,f=B.pop(key);q=(ruins,k,m);a,b=B.setdefault(q,([],[]));base=len(a);a.extend(tuple(p+rot@(Vector(t)-p)) for t in v);b.extend(tuple(i+base for i in face) for face in f)

def rod(m,a,b,w,d=None):
 a,b=Vector(a),Vector(b);delta=b-a;rot=delta.to_track_quat('Z','Y');center=(a+b)/2;d=w if d is None else d
 add(m,[tuple(center+rot@Vector((x*w/2,y*d/2,z*delta.length/2))) for x,y,z in unit],faces)
C=ruins
for name,start,end,width,tear in [('Эстакада A / запад',(-39,-28,11),(-6,-15,17),5.7,True),('Эстакада A / восток',(4,-11,12),(41,1,14),5.7,False),('Эстакада B / съезд',(39,2,14),(64,-8,8),4.5,True),('Эстакада B / обвал',(69,-10,3),(78,-18,-2),4.5,False),('Пешеходный мост',(14,14,23),(23,17,24),3.2,True),('Второй обрыв',(30,18,19),(34,19,26),3.2,False)]:
 tag=name;a,b=Vector(start),Vector(end);along=b-a;length=along.length;side=Vector((-along.y,along.x,0)).normalized();up=Vector((0,0,1));n=max(6,round(length/2.3));
 for j in range(n):
  t=j/n;u=(j+1)/n;lo=a+along*t;hi=a+along*u
  for k in range(5):
   p=side*((k/5-.5)*width);q=side*(((k+1)/5-.5)*width);tip=(along.normalized()*r.uniform(-1.6,.7)) if (j==n-1 if tear else j==0) else Vector((0,0,0));v=[lo+p,hi+p,hi+q,lo+q]; indices=(1,2) if tear else (0,3);v[indices[0]]+=tip;v[indices[1]]+=tip;add(asphalt,[tuple(x) for x in v]+[tuple(x-up*.52) for x in v],[(0,1,2,3),(7,6,5,4),(1,0,4,5),(2,1,5,6),(3,2,6,7),(0,3,7,4)])
  if 1<j<n-2 and j%4==2:
   p=lo-up*.6;rod(stone[2],(p.x,p.y,-5),p,1.35,1.7);rod(stone[1],p-side*width*.43,p+side*width*.43,.63,1.)
  for sign in (-1,1):
   p=lo+side*(sign*width*.49);q=hi+side*(sign*width*.49)
   rod(stone[2],p-up*.40,q-up*.40,.32,.43)
   if r.random()>.19:rod(trim,p+up*.72,q+up*.72,.10);rod(rust,p,p+up*.72,.09)
  if j%2==0:rod(stone[1],lo+up*.025,lo+along*.52/n+up*.025,.075,.026)
 tip=b if tear else a;f=along.normalized()*(1 if tear else -1)
 for i in range(13):
  p=tip+side*r.uniform(-width*.5,width*.5)-up*r.uniform(.19,.53);q=p+f*r.uniform(.3,1.25)-up*r.uniform(.05,.55);rod(rust,p,q,.037);rod(rust,q,q+f*r.uniform(.12,1.04)-up*r.uniform(.2,1.25),.033)
 for i in range(21):
  q=tip+f*r.uniform(.4,5)+side*r.uniform(-width,width*.9);k=r.uniform(.26,1.1);blob(r.choice(stone),q.x,q.y,r.uniform(-.24,.4),k,k*.79,k*.43,0)
# A twisted crane stands on a roof near the interchange.
tag='Сломанный строительный кран';p=Vector((30,-18,15));top=p+Vector((1.4,0,12));end=top+Vector((10,5,-4))
for dx,dy in [(-.43,-.43),(-.43,.43),(.43,-.43),(.43,.43)]:
 d=Vector((dx,dy,0));rod(rust,p+d,top+d,.10)
 for i in range(10):rod(rust,p+(top-p)*i/10+d,p+(top-p)*(i+1)/10-d,.063)
for j in range(10):
 a=top+(end-top)*j/10;b=top+(end-top)*(j+1)/10;u=Vector((0,0,.65));rod(rust,a,b,.12);rod(rust,a+u,b+u,.11);rod(rust,a,b+u,.07)
rod(trim,end,end-Vector((0,0,4.3)),.024)
# Connected archipelago. Streets are kept clear through the middle of each island.
blocks=coll('07 / Затопленные улицы и опоры');network=coll('08 / Связанные мосты');routes=[];nodes={}
for row in range(4):
 for col in range(5):nodes[col,row]=Vector(((col-2)*110+r.uniform(-10,10),125+row*110+r.uniform(-10,10),7))
for (col,row),p in nodes.items():
 name=f'Затопленные улицы {row+1}.{col+1}';C=blocks;tag=name
 # No shared foundation: towers emerge individually from the flood.
 box(asphalt,p.x,p.y,6.77,9,9,.46,r.uniform(-.13,.13));box(stone[2],p.x,p.y,1.0,3.5,3.7,11.2)
 dirs=[]
 for dc,dr in [(1,0),(-1,0),(0,1),(0,-1)]:
  q=nodes.get((col+dc,row+dr))
  if q is not None:dirs.append((q-p).normalized())
 if (col,row)==(2,0):dirs.append((Vector((-20,27.5,7))-p).normalized())
 for direction in dirs:
  side=Vector((-direction.y,direction.x,0));up=Vector((0,0,1));end=p+direction*29.5
  rod(asphalt,p-up*.23,end-up*.23,.46,8.0)
  for t in (10,23):
   q=p+direction*t;rod(stone[2],q-up*10,q-up*.46,1.6,1.8)
   rod(stone[1],q-up*.9-side*3.5,q-up*.9+side*3.5,.65,.95)
  for sign in (-1,1):
   for a in (5,12,19,26):
    q=p+direction*a+side*(sign*3.97);rod(trim,q+up*.71,q+direction*2.85+up*.71,.095);rod(trim,q,q+up*.71,.10)
  for t in (8,13,18,23,27):
   q=p+direction*t+up*.013;rod(stone[1],q-direction*.62,q+direction*.62,.075,.022)
 for j in range(23):
  u,v=r.uniform(-30,30),r.uniform(-30,30)
  k=r.uniform(.45,2.3);blob(r.choice(stone),p.x+u,p.y+v,r.uniform(-.65,.12),k,k*.73,k*.49,0)
 slots=[(-21,-20),(19,-19),(-20,18),(19,19),(-9,21),(9,-21),(21,9)]
 if (col,row) in [(0,0),(4,3)]:slots.append((-22,-8))
 for j,(u,v) in enumerate(slots):
  if col in (0,4) or row==3:continue
  big=j<4;w=r.uniform(8,12) if big else r.uniform(5.8,7.4);d=r.uniform(8,12) if big else r.uniform(5.8,7.4)
  xx=p.x+u+r.uniform(-1.45,1.45);yy=p.y+v+r.uniform(-1.45,1.45);h=r.uniform(17,74) if big else r.uniform(10,31)
  if big and r.random()<.24:h=r.uniform(80,109)
  name=f'Сектор {row+1}.{col+1} / {j+1}';building(name,xx,yy,w,d,h,r.randrange(5),r.uniform(.08,.47))
  yaw=r.uniform(-.13,.13);rot=Matrix.Rotation(yaw,3,'Z');origin=Vector((xx,yy,0))
  for c in (arch,veg):
   for m in bpy.data.materials:
    key=(c,name,m)
    if key in B:
     points=B[key][0];points[:]=[tuple(origin+rot@(Vector(t)-origin)) for t in points]
 for dc,dr in [(1,0),(0,1)]:
  if (col+dc,row+dr) in nodes:
   q=nodes[col+dc,row+dr];axis=(q-p).normalized();routes.append((p+axis*29.5,q-axis*29.5,(col,row),(col+dc,row+dr)))
# A long approach connects the old district to the central southern island.
core=Vector((-20,27.5,27.1)); q=nodes[2,0];direction=(Vector((core.x,core.y,q.z))-q).normalized();routes.append((core,q+direction*29.5,('старый',0),(2,0)))
visited={('старый',0)}
while True:
 old=len(visited)
 for _,_,a,b in routes:
  if a in visited or b in visited:visited.update((a,b))
 if len(visited)==old:break
assert len(routes)==32 and len(visited)==21
# Deliberately irregular skyline: displaced skyscrapers in flooded blocks between the islands.
mega=coll('09 / Наклонные небоскрёбы')
for j,(x,y,w,d,h,rx,ry) in enumerate([(-166,79,27,32,128,-.15,.34),(-62,72,31,23,155,-.24,-.33),(52,71,25,27,109,-.29,.27),(162,75,31,27,146,-.19,-.31),(-169,181,28,32,162,.22,.27),(-56,181,25,29,123,-.24,-.34),(57,178,34,25,175,.26,.22),(164,180,25,33,132,-.21,-.36),(-165,290,26,27,137,-.23,.29),(-55,294,27,31,155,.17,-.31),(55,289,33,28,148,-.18,.28),(164,291,27,31,169,.22,-.28)]):
 name=f'Небоскрёб {j+1:02}';building(name,x,y,w,d,h,j%5,.55)
 C=arch;tag=name
 # Asymmetric mechanical crowns and broken antenna frames.
 for k in range(3):
  hh=(3-k)*1.6;u=(-1)**j*(k+1)*w*.065
  box(stone[(j+1)%5],x+u,y-d*.12,h+1+k*2.6,w*(.51-k*.12),d*(.39-k*.1),hh)
  box(trim,x+u,y-d*.12,h+1+k*2.6+hh*.5,w*(.52-k*.12),d*(.40-k*.1),.18)
 rod(rust,(x+w*.10,y-d*.15,h+7),(x+w*.07,y-d*.15,h+13+j%5),.18)
 rod(trim,(x+w*.10,y-d*.15,h+9),(x+w*.16,y+d*.01,h+10),.075)
 # Rotate the geometry around the submerged foundation, including roof gardens.
 rot=Matrix.Rotation(r.uniform(-.22,.22),3,'Z')@Matrix.Rotation(ry,3,'Y')@Matrix.Rotation(rx,3,'X');p=Vector((x,y,-4))
 for key in list(B):
  c,k,m=key
  if k==name:
   v,f=B.pop(key);aa,bb=B.setdefault((mega,k,m),([],[]));base=len(aa);aa.extend(tuple(p+rot@(Vector(t)-p)) for t in v);bb.extend(tuple(i+base for i in face) for face in f)
 C=mega;tag=name+' / обломки'
 for k in range(13):
  u,v=r.uniform(-w*.8,w*.8),r.uniform(-d*.75,d*.75);q=r.uniform(.4,2.4);blob(r.choice(stone),x+u,y+v,r.uniform(-.55,.48),q,q*.8,q*.62,0)

C=network
for i,(start,end,_,__) in enumerate(routes):
 mode=i%3;tag=f'Мост {i+1:02} / '+['вантовый','ферменный','эстакадный'][mode]
 vec=end-start;length=vec.length;axis=vec.normalized();lat=Vector((-axis.y,axis.x,0)).normalized();up=Vector((0,0,1));n=round(length/3);gap=n//2;width=8;z=start.z;broken=i%5==2
 def P(t,u=0,h=0):return start+vec*t+lat*u+up*h
 for j in range(n):
  if broken and gap<=j<=gap+2:continue
  a=j/n;b=(j+1)/n
  for k in range(6):
   u=(k/6-.5)*width;v=((k+1)/6-.5)*width
   delta=r.uniform(-.018,.018) if broken and j in (gap-1,gap+3) else 0
   aa=a+(delta if j==gap+3 else 0);bb=b+(delta if j==gap-1 else 0)
   q=[P(aa,u),P(bb,u),P(bb,v),P(aa,v)];add(asphalt,[tuple(p) for p in q]+[tuple(p-up*.65) for p in q],[(0,1,2,3),(7,6,5,4),(1,0,4,5),(2,1,5,6),(3,2,6,7),(0,3,7,4)])
  for side in (-1,1):
   u=side*width*.48;rod(stone[2],P(a,u,-.45),P(b,u,-.45),.42,.6)
   if not broken or j%4!=0:rod(trim,P(a,u,.89),P(b,u,.89),.085);rod(trim,P(a,u),P(a,u,.89),.08)
   if mode==1:
    rod(rust,P(a,u,4.7),P(b,u,4.7),.23);rod(rust,P(a,u,0),P(b,u,4.7),.145);rod(rust,P(a,u,4.7),P(b,u,0),.12)
   if j%8==0 and j>0:
    rod(stone[2],P(a,u*.58,-z-5),P(a,u*.58,-.55),1.36,1.7);rod(stone[1],P(a,0,-.93),P(a,u,-.93),.63,1.15)
  if mode==1 and j%2==0:rod(trim,P(a,-width*.48,4.7),P(a,width*.48,4.7),.16)
  if j%2==0:
   for u in (-width*.23,0,width*.23):rod(stone[1],P(a,u,.018),P(a+.45/n,u,.018),.075,.024)
 if mode==0:
  for t in (.23,.76):
   h=15+i%6
   for side in (-1,1):
    u=side*width*.54;rod(stone[1],P(t,u,-z-4),P(t,u*.78,h),1.1,1.3)
    for k in range(1,7):
     for direction in (-1,1):
      q=t+direction*k*.031
      if not broken or not gap/n<q<(gap+3)/n:rod(trim,P(t,u*.78,h-k*.53),P(q,u*.86,.35),.075)
   rod(stone[1],P(t,-width*.42,h-2),P(t,width*.42,h-2),.67,.9)
 if broken:
  # Continuous temporary steel road around the blocked middle spans.
  t0=(gap-2)/n;t1=gap/n;t2=(gap+3)/n;t3=(gap+5)/n;offset=width*.77
  for aa,bb,ua,ub in [(t0,t1,0,offset),(t1,t2,offset,offset),(t2,t3,offset,0)]:
   w=1.65;pts=[P(aa,ua-w,.2),P(bb,ub-w,.2),P(bb,ub+w,.2),P(aa,ua+w,.2)];add(trim,[tuple(p) for p in pts]+[tuple(p-up*.28) for p in pts],[(0,1,2,3),(7,6,5,4),(1,0,4,5),(2,1,5,6),(3,2,6,7),(0,3,7,4)])
   for side in (-1,1):
    rod(rust,P(aa,ua+w*side,.97),P(bb,ub+w*side,.97),.11);rod(rust,P(aa,ua+w*side,.20),P(aa,ua+w*side,.97),.12)
  for t in (t1,t2):rod(stone[2],P(t,offset,-z-4),P(t,offset,.04),1.12,1.4)
  for t,sign in [(gap/n,1),((gap+3)/n,-1)]:
   for j in range(15):
    u=r.uniform(-width*.5,width*.5);p=P(t,u,-r.uniform(.12,.53));q=p+axis*sign*r.uniform(.4,1.7)-up*r.uniform(0,.53);rod(rust,p,q,.041);rod(rust,q,q+axis*sign*.49-up*r.uniform(.2,1.1),.034)
  for j in range(13):
   p=P((gap+r.uniform(-1,4))/n,r.uniform(-width,width),-z);k=r.uniform(.32,1.55);blob(r.choice(stone),p.x,p.y,r.uniform(-.4,.3),k,k*.8,k*.4,0)
# Extend the water plane under the whole map.
key=next(k for k in B if k[2]==water);v,f=B[key];v[:]=[(x*6,(y-25)*6+140,z) for x,y,z in v]
print(f'Город: {len(buildings)} зданий; внешние мосты исключены.',flush=True)
for (c,name,m),(v,f) in B.items():
 if c in (blocks,network):continue
 mesh=bpy.data.meshes.new(name+' / '+m.name);mesh.from_pydata(v,[],f);mesh.update();o=bpy.data.objects.new(mesh.name,mesh);c.objects.link(o);o.data.materials.append(m)
 if name in OFFSETS:o.location=(*OFFSETS[name],0)
 if m in clouds or m in leaves:
  mesh.polygons.foreach_set('use_smooth',[True]*len(mesh.polygons))
print('Meshes:',len(B),'polygons:',sum(len(f) for v,f in B.values()),flush=True)
B.clear()
del v,f
scatter(S)
add_waterfront(S)
fill_center(S)

def camera(name,loc,target,lens):
 data=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,data);studio.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();data.lens=lens;data.clip_end=2400;return o
S.camera=camera('01 / Панорама каналов',(435,-400,585),(0,213,46),46)
camera('04 / Сеть мостов',(214,20,185),(17,187,9),39)
camera('05 / Наклонные небоскрёбы',(225,-20,158),(7,135,66),37)
camera('02 / Разбитая гостиница',(38,-36,61),(5,4,28),48)
camera('03 / Обрушенная развязка',(73,-76,85),(18,-9,16),47)
S.world=bpy.data.worlds.new('Прибрежный свет');S.world.use_nodes=True;bn=S.world.node_tree.nodes.get('Background');bn.inputs[0].default_value=(.57,.77,.89,1);bn.inputs[1].default_value=.49
l=bpy.data.lights.new('Солнце сквозь облака','SUN');l.energy=3.2;l.angle=.17;o=bpy.data.objects.new(l.name,l);studio.objects.link(o);o.rotation_euler=Vector((.74,.44,-1)).to_track_quat('-Z','Y').to_euler()
S.render.engine='CYCLES';S.cycles.samples=12;S.cycles.use_denoising=True;S.cycles.max_bounces=4;S.cycles.diffuse_bounces=2;S.render.resolution_x=1440;S.render.resolution_y=864;S.render.resolution_percentage=100;S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S.view_settings.exposure=.29
for screen in bpy.data.screens:
 for area in screen.areas:
  if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
S.render.image_settings.file_format='JPEG';S.render.image_settings.quality=94;S.render.filepath='//Panorama.jpg';bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('Drowned-City.blend'),compress=True)
if '--render' in sys.argv:bpy.ops.render.render(write_still=True)
