import bpy,math,re,random,os
from mathutils import Vector,Matrix
from collections import defaultdict

FACES=((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))
UNIT=((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))
def mat(name,col,rough=.75,metal=0):
 m=bpy.data.materials.new(name);m.use_nodes=True;m.diffuse_color=(*col,1);p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*col,1);p.inputs['Roughness'].default_value=rough;p.inputs['Metallic'].default_value=metal;return m
class Kit:
 def __init__(self):self.v=[];self.f=[];self.idx=[];self.m=[]
 def add(self,v,f,m):
  i=len(self.v);self.v.extend(v);self.f.extend(tuple(i+j for j in a) for a in f);self.idx.extend([self.m.index(m) if m in self.m else len(self.m)]*len(f));
  if m not in self.m:self.m.append(m)
 def box(self,x,y,z,w,d,h,m,angle=0):
  c,s=math.cos(angle),math.sin(angle);self.add([(x+i*w*c/2-j*d*s/2,y+i*w*s/2+j*d*c/2,z+k*h/2) for i,j,k in UNIT],FACES,m)
 def strip(self,x0,x1,y0,y1,z,h,m):
  if x1>x0 and y1>y0:self.box((x0+x1)/2,(y0+y1)/2,z,x1-x0,y1-y0,h,m)
 def mesh(self,name):
  mesh=bpy.data.meshes.new(name);mesh.from_pydata(self.v,[],self.f);mesh.update()
  for m in self.m:mesh.materials.append(m)
  mesh.polygons.foreach_set('material_index',self.idx);return mesh

def templates(expanded=False):
 concrete=mat('Интерьер / бетон этажей',(.30,.33,.32));wall=mat('Интерьер / облупленная штукатурка',(.66,.60,.47));tile=mat('Интерьер / плитка подъезда',(.30,.40,.34));wood=mat('Интерьер / тёмное дерево',(.26,.12,.061));metal=mat('Интерьер / крашеная сталь',(.19,.29,.29),.45,.38);black=mat('Интерьер / экран и пластик',(.021,.035,.038),.33);fabric=mat('Интерьер / выцветшая обивка',(.21,.30,.21));cloth=mat('Интерьер / ткань выгоревшая',(.46,.24,.15));paper=mat('Интерьер / бумага и керамика',(.74,.71,.52));warning=mat('Интерьер / разметка',(.85,.46,.12));blue=mat('Интерьер / матовое стекло',(.10,.36,.38),.26,.32);fixture=mat('Интерьер / рассеиватели',(.78,.84,.71));rust=mat('Интерьер / мокрые пятна',(.14,.19,.134))
 # Damp, peeling material rather than flat partition colour.
 for m in (wall,concrete,tile):
  nt=m.node_tree;p=nt.nodes.get('Principled BSDF');tex=nt.nodes.new('ShaderNodeTexNoise');tex.inputs['Scale'].default_value=22;tex.inputs['Detail'].default_value=4;coord=nt.nodes.new('ShaderNodeTexCoord');nt.links.new(coord.outputs['Generated'],tex.inputs['Vector']);r=nt.nodes.new('ShaderNodeValToRGB');c=p.inputs['Base Color'].default_value[:];r.color_ramp.elements[0].position=.16;r.color_ramp.elements[0].color=tuple(v*.47 for v in c[:3])+(1,);r.color_ramp.elements[1].position=.81;r.color_ramp.elements[1].color=c;nt.links.new(tex.outputs['Fac'],r.inputs[0]);nt.links.new(r.outputs[0],p.inputs['Base Color']);bn=nt.nodes.new('ShaderNodeBump');bn.inputs['Strength'].default_value=.16;bn.inputs['Distance'].default_value=.05;nt.links.new(tex.outputs['Fac'],bn.inputs['Height']);nt.links.new(bn.outputs[0],p.inputs['Normal'])
 def floor(kind):
  k=Kit();R=random.Random(470+kind)
  # Four floor plates surround the continuous lift/stair opening.
  for x0,x1,y0,y1 in [(-.5,.5,-.5,.04),(-.5,.5,.30,.5),(-.5,-.23,.04,.30),(.22,.5,.04,.30)]:k.strip(x0,x1,y0,y1,-.025,.052,concrete)
  k.strip(-.495,.495,-.103,.036,.007,.013,tile)
  # Main corridor, rooms on both sides, open hinged doors.
  def partition(x0,x1,y,door=None):
   if door is None:k.strip(x0,x1,y-.011,y+.011,.505,.98,wall);return
   half=.072 if kind>=5 else .046; a,b=door-half,door+half;k.strip(x0,a,y-.011,y+.011,.505,.98,wall);k.strip(b,x1,y-.011,y+.011,.505,.98,wall);k.strip(a,b,y-.011,y+.011,.875,.24,wall)
   if kind>=5:return
   for x in (a,b):k.box(x,y,.39,.011,.027,.78,wood)
   k.box(door,y,.777,.102,.027,.03,wood);angle=R.choice((-1,1))*R.uniform(.85,1.30);left=a+.005
   k.box(left+.043*math.cos(angle),y+.043*math.sin(angle),.37,.086,.012,.735,wood,angle);k.box(left+.074*math.cos(angle),y+.074*math.sin(angle),.365,.014,.017,.025,metal,angle)
  for a,b,d in [(-.49,-.17,-.31),(-.17,.16,0),(.16,.49,.305)]:partition(a,b,-.13,d)
  for x in (-.17,.16):
   if kind not in (5,6,8):k.box(x,-.312,.51,.014,.358,.98,wall)
  for a,b,d in [(-.49,-.24,-.37),(.23,.49,.36)]:partition(a,b,.066,d)
  for x in (-.235,.227):k.box(x,.274,.5,.016,.43,1,wall)
  # Lift shaft with open landing doors, cables and illuminated call indicators.
  for x in (-.225,-.085):k.box(x,.169,.5,.012,.24,1,metal)
  k.box(-.153,.28,.5,.145,.017,1,concrete);k.box(-.155,.054,.866,.135,.023,.26,metal)
  for x in (-.222,-.091):k.box(x,.053,.38,.013,.024,.76,metal)
  for x in (-.203,-.105):k.box(x,.074,.35,.031,.013,.69,metal)
  k.box(-.153,.052,.77,.062,.017,.035,warning);k.box(-.079,.044,.43,.012,.012,.12,metal);k.box(-.079,.037,.44,.007,.005,.019,warning)
  for xx in (-.188,-.125):k.box(xx,.254,.49,.003,.004,.98,metal)
  # Return staircase: two flights meeting at an intermediate landing.
  for i in range(9):
   yy=.067+i*.023;z=.028+i*.052;k.box(-.008,yy,z,.122,.027,.058,concrete);k.box(-.008,yy-.011,z+.031,.118,.005,.004,warning)
   yy=.254-i*.023;z=.538+i*.052;k.box(.145,yy,z,.126,.027,.058,concrete)
  k.strip(-.076,.211,.253,.30,.49,.065,concrete);k.strip(.083,.214,.036,.069,.975,.05,concrete)
  for x,reverse in [(-.066,False),(.205,True)]:
   for i in range(9):
    yy=.067+i*.023 if not reverse else .254-i*.023;z=(.028 if not reverse else .538)+i*.052;k.box(x,yy,z+.128,.008,.008,.26,metal);k.box(x,yy,z+.254,.013,.026,.017,metal)
  for yy in (-.46,.46):
   for x in (-.47,.47,-.16,.16):k.box(x,yy,.505,.028,.022,.98,concrete)
  for x in (-.34,0,.34):k.box(x,-.064,.975,.077,.025,.018,fixture)
  # Desks, monitors, small appliances, beds, sofas and TVs.
  def desk(x,y,angle=0):
   k.box(x,y,.25,.115,.067,.022,wood,angle)
   for sx in (-1,1):
    for sy in (-1,1):k.box(x+sx*.047,y+sy*.026,.125,.009,.009,.249,metal)
   k.box(x,y+.018,.277,.033,.018,.014,black);k.box(x,y+.021,.323,.05,.009,.066,black);k.box(x,y+.016,.326,.043,.003,.051,blue);k.box(x,y-.009,.267,.037,.016,.009,metal);k.box(x+.041,y,.276,.016,.022,.008,paper)
   k.box(x,y-.071,.145,.054,.043,.03,fabric);k.box(x,y-.089,.227,.052,.009,.16,fabric);k.box(x,y-.07,.070,.007,.007,.132,metal);k.box(x,y-.07,.025,.05,.007,.016,metal)
  def shelf(x,y):
   for z in (.052,.29,.54,.75):k.box(x,y,z,.105,.03,.012,wood)
   for u in (-.05,.05):k.box(x+u,y,.38,.009,.031,.75,wood)
   for z in (.102,.34,.59):
    for j in (-3,-2,0,1,3):k.box(x+j*.012,y,z,.011,.019,.083,R.choice((cloth,paper,tile)))
  def bed(x,y):
   k.box(x,y,.112,.110,.134,.112,wood);k.box(x,y,.181,.106,.131,.067,paper);k.box(x,y-.016,.219,.106,.095,.019,fabric);k.box(x,y+.043,.229,.071,.033,.023,paper);k.box(x,y+.068,.211,.111,.014,.38,wood)
  def tv(x,y):
   k.box(x,y,.09,.127,.038,.16,wood);k.box(x,y,.266,.104,.021,.176,black);k.box(x,y-.011,.268,.093,.003,.151,blue);k.box(x,y,.181,.047,.026,.019,metal)
  if kind in (0,2):
   for x in (-.39,-.26,-.048,.085,.26,.40):desk(x,-.315+R.uniform(-.038,.034));
   for x in (-.42,.38):shelf(x,.445);desk(x,.32)
   k.box(.027,-.035,.015,.17,.065,.022,tile)
  elif kind==1:
   bed(-.35,-.355);bed(.35,-.355);tv(.014,-.205);k.box(0,-.359,.13,.20,.065,.13,cloth);k.box(0,-.386,.254,.20,.021,.208,cloth)
   for x in (-.092,.092):k.box(x,-.359,.196,.021,.068,.24,cloth)
   shelf(-.408,.448);tv(.36,.43);k.box(.353,.28,.105,.176,.052,.14,fabric);k.box(.353,.255,.221,.176,.016,.19,fabric)
   for x in (-.4,-.335,-.27):k.box(x,.202,.14,.059,.048,.28,wood)
   k.box(-.337,.20,.286,.19,.054,.016,paper);k.box(-.33,.193,.297,.045,.023,.008,metal);k.box(-.275,.23,.27,.028,.009,.085,metal)
  elif kind==3:
   # Lobby reception, noticeboard, bench, shelving. Stair/elevator core stays accessible.
   k.box(-.29,-.277,.16,.25,.054,.32,wood);k.box(-.29,-.277,.327,.267,.075,.021,metal);desk(.32,-.343);shelf(-.41,.419);tv(.33,.42)
   k.box(.28,.186,.13,.145,.041,.07,wood);k.box(.28,.203,.242,.145,.011,.175,wood)
   for x in (-.31,-.28,-.25):k.box(x,-.297,.35,.023,.016,.018,paper)
  elif kind==4:
   k.box(.32,-.365,.202,.19,.052,.403,metal);shelf(-.4,-.405);desk(-.03,-.33);k.box(.32,.37,.182,.165,.066,.364,metal);shelf(-.39,.42)
  elif kind==5: # Open office, with low cubicle dividers for vaulting.
   for x in (-.40,-.24,.24,.40):desk(x,-.413)
   for x in (-.37,.37):
    k.box(x,-.265,.127,.112,.021,.254,metal);k.box(x,.40,.154,.17,.095,.298,wood);k.box(x,.40,.308,.17,.098,.02,paper)
   k.box(0,-.32,.005,.24,.29,.010,tile)
  elif kind==6: # Break room with counters and an open centre aisle.
   k.box(-.35,-.423,.125,.26,.083,.25,wood);k.box(-.35,-.42,.26,.27,.092,.026,metal);k.box(-.38,-.422,.279,.068,.055,.012,blue)
   k.box(.39,-.423,.286,.12,.085,.57,metal);k.box(.32,-.292,.131,.17,.082,.262,wood);k.box(.32,-.292,.27,.18,.092,.025,paper)
   tv(-.37,.43);k.box(.38,.39,.132,.148,.093,.264,fabric)
  elif kind==7: # Archive: shelving stays at the room ends, with a clear central route.
   for x in (-.42,-.26,.28,.43):shelf(x,-.452)
   for x in (-.38,.38):shelf(x,.447)
   for x in (-.30,.31):k.box(x,-.29,.107,.10,.07,.214,wood)
  elif kind==8: # Workshop: staggered workbenches and fallen crates.
   for x in (-.37,.36):
    k.box(x,-.415,.129,.19,.09,.253,metal);k.box(x,-.415,.267,.20,.096,.023,wood);k.box(x+.043,-.41,.302,.027,.013,.054,warning)
    k.box(x,-.247,.085,.106,.075,.17,wood,.13*math.copysign(1,x));k.box(x,.444,.193,.16,.067,.385,metal)
  elif kind==9: # Hotel rooms, with beds and intact doorways off the hall.
   for x in (-.36,0,.36):bed(x,-.41)
   tv(-.39,.435);tv(.39,.435);k.box(-.365,.335,.115,.18,.052,.23,fabric);k.box(.37,.34,.088,.15,.075,.176,wood)
  for _ in range(12 if kind>=5 else 27):
   x=R.uniform(-.44,.44);y=R.uniform(-.47,.45)
   if (-.23<x<.22 and .037<y<.3) or (kind>=5 and (abs(y)<.172 or abs(x)<.105)):continue
   k.box(x,y,.014,R.uniform(.008,.034),R.uniform(.005,.029),R.uniform(.004,.019),R.choice((paper,rust,concrete)),R.random()*6)
  return k.mesh(['Офис','Жилой этаж','Офис / архив','Вестибюль','Технический этаж','Открытый офис','Кафе для сотрудников','Архив / свободные проходы','Мастерская','Гостиничные номера'][kind])
 levels=[floor(i) for i in range(5,10)] if expanded else [floor(i) for i in range(5)]
 k=Kit();k.box(-.155,.167,.045,.115,.166,.079,metal);k.box(-.155,.241,.404,.115,.013,.742,metal);k.box(-.209,.165,.41,.01,.158,.74,metal);k.box(-.099,.165,.41,.01,.158,.74,metal);k.box(-.154,.165,.78,.119,.167,.025,metal);k.box(-.155,.158,.75,.065,.074,.013,fixture)
 lift=k.mesh('Кабина лифта / двери раздвинуты')
 k=Kit();k.box(-.06,-.504,.388,.016,.035,.777,metal);k.box(.06,-.504,.388,.016,.035,.777,metal);k.box(0,-.504,.779,.136,.035,.032,metal)
 for sign in (-1,1):
  angle=sign*.93;k.box(sign*.045,-.538,.368,.055,.009,.726,metal,angle);k.box(sign*.045,-.541,.48,.041,.004,.34,blue,angle)
 k.box(0,-.509,.817,.073,.018,.038,warning);k.strip(-.09,.09,-.556,-.47,-.02,.045,concrete);entry=k.mesh('Наружный вход / раскрытые створки')
 return levels,lift,entry,(concrete,wall,tile,wood,metal,black,blue,warning,paper)

def key_for(o):
 if o.type!='MESH' or 'обломки' in o.name:return None
 parts=o.name.split(' / ')
 if len(parts)<2:return None
 if parts[0].startswith('Сектор ') and re.fullmatch(r'\d+',parts[1]):return ' / '.join(parts[:2])
 return parts[0]

def building_body(objs):
 for o in objs:
  mesh=o.data
  if not mesh.materials or not mesh.materials[0] or not mesh.materials[0].name.startswith('Бетон / ') or len(mesh.vertices)<8 or len(mesh.polygons)<6:continue
  v=[x.co.copy() for x in mesh.vertices[:8]];x=v[1]-v[0];y=v[3]-v[0];z=v[4]-v[0]
  if min(x.length,y.length)<4 or z.length<16 or abs(x.normalized().dot(z.normalized()))>.002 or abs(y.normalized().dot(z.normalized()))>.002 or abs(z.normalized().z)<.60:continue
  if max((v[i]-p).length for i,p in [(2,v[0]+x+y),(5,v[0]+x+z),(7,v[0]+y+z),(6,v[0]+x+y+z)])>.02:continue
  return o,v[0]+x*.5+y*.5+z.normalized()*8,x.normalized(),y.normalized(),z.normalized(),x.length+.30,y.length+.30,z.length-8
 return None

def shell_mesh(mesh,frame,W,D,H,step,body,entry_lvl):
 verts=[v.co.copy() for v in mesh.vertices];polys=[tuple(p.vertices) for p in mesh.polygons];m=mesh.materials[0];name=m.name;inv=frame.inverted();relative=[inv@v for v in verts];R=random.Random(sum(ord(x) for x in mesh.name));out=Kit();extra=[];removed=set();changed=False
 is_glass=name.startswith('Стекло');is_stone=name.startswith('Бетон');is_trim=name.startswith('Алюминий');
 if not (is_glass or is_stone or is_trim):return mesh
 for j in range(len(polys)-5):
  f=polys[j];
  if len(f)!=4:continue
  i=f[0]
  if f!=(i,i+3,i+2,i+1) or len(verts)<i+8 or any(polys[j+k]!=tuple(i+t for t in FACES[k]) for k in range(1,6)):continue
  q=relative[i:i+8];xx=[p.x for p in q];yy=[p.y for p in q];zz=[p.z for p in q];a,b=min(xx),max(xx);c,d=min(yy),max(yy);lo,hi=min(zz),max(zz);mx=(a+b)/2;my=(c+d)/2;mz=(lo+hi)/2
  if body and i==0:
   out.strip(a,b,c,d,-7.78,.43,m)
  elif is_stone and b-a>W*.93 and d-c>D*.93 and hi-lo<1.35 and hi<H+.1:
   # Replace solid façade bands by edge beams; the stairs and lifts stay unobstructed.
   ew=min(.27,W*.026);ed=min(.26,D*.026)
   out.strip(a,a+ew,c,d,mz,hi-lo,m);out.strip(b-ew,b,c,d,mz,hi-lo,m);out.strip(a+ew,b-ew,d-ed,d,mz,hi-lo,m)
   if abs(mz-entry_lvl*step)<.58:out.strip(a+ew,-W*.055,c,c+ed,mz,hi-lo,m);out.strip(W*.055,b-ew,c,c+ed,mz,hi-lo,m)
   else:out.strip(a+ew,b-ew,c,c+ed,mz,hi-lo,m)
  elif my<-D*.492 and abs(mx)<max(.38,W*.052) and hi>entry_lvl*step+.03 and lo<entry_lvl*step+step*.76 and (is_glass or is_trim):pass
  elif is_glass and (R.random()<.27 or name.endswith(' / 3')):
   # Keep irregular shards in the opening rather than an intact rectangular pane.
   if R.random()<.72:
    u,vv=(Vector((a,my,lo)),Vector((b,my,lo))) if b-a>d-c else (Vector((mx,c,lo)),Vector((mx,d,lo)))
    for t in (0.,.70):
     left=u.lerp(vv,t);right=u.lerp(vv,t+.30);tip=u.lerp(vv,t+R.uniform(.02,.27));tip.z+=R.uniform(.16,.77)*(hi-lo);out.add([left,right,tip],[(0,1,2)],m)
  else:continue
  changed=True;removed.update(range(j,j+6))
 if not changed:return mesh
 faces=[p for j,p in enumerate(polys) if j not in removed];used=sorted({i for f in faces for i in f});remap={i:n for n,i in enumerate(used)};v=[verts[i] for i in used];result=[tuple(remap[i] for i in f) for f in faces];i=len(v);v.extend(frame@Vector(p) for p in out.v);result.extend(tuple(i+j for j in f) for f in out.f)
 new=bpy.data.meshes.new(mesh.name+' / полый фасад');new.from_pydata(v,[],result);new.materials.append(m);new.update();return new

def apply_interiors(scene):
 if bpy.data.collections.get('13 / Интерьеры всех зданий'):raise RuntimeError('Интерьеры уже созданы')
 group=defaultdict(list)
 for o in scene.objects:
  if key:=key_for(o):group[key].append(o)
 floors,lift,entry,mats=templates();interiors=bpy.data.collections.new('13 / Интерьеры всех зданий');scene.collection.children.link(interiors);cache={};stats=[0,0];layouts={}
 scene.view_layers[0].update()
 for key,objs in sorted(group.items()):
  body=building_body(objs)
  if not body:continue
  o,base,x,y,z,W,D,H=body
  N=max(2,round(H/3.15));step=H/N;entry_level=min(N-1,1);frame=Matrix((x,y,z)).transposed().to_4x4();frame.translation=base;world=o.matrix_world@frame
  coll=bpy.data.collections.new(key);interiors.children.link(coll);layouts[key]=(world,W,D,step)
  for f in range(N):
   kind=3 if f==entry_level else 4 if f==N-1 else [1,0,1,2,0][(f+sum(map(ord,key)))%5]
   ob=bpy.data.objects.new(f'{key} / {f+1:02} / {floors[kind].name}',floors[kind]);coll.objects.link(ob);ob.matrix_world=world@Matrix.Translation((0,0,f*step))@Matrix.Diagonal((W*.984,D*.984,step,1))
  for nm,mesh,f in [('Лифт / кабина',lift,min(N-1,2)),('Вход / открытые двери',entry,entry_level)]:
   obj=bpy.data.objects.new(key+' / '+nm,mesh);coll.objects.link(obj);obj.matrix_world=world@Matrix.Translation((0,0,f*step))@Matrix.Diagonal((W,D,step,1))
  for item in objs:
   mesh=item.data
   if mesh not in cache:cache[mesh]=shell_mesh(mesh,frame,W,D,H,step,item==o,entry_level)
   item.data=cache[mesh]
  stats[0]+=1;stats[1]+=N
 for i in range(5):
  m=bpy.data.materials.get('Стекло / '+str(i))
  if not m:continue
  nt=m.node_tree;p=nt.nodes.get('Principled BSDF');out=nt.nodes.get('Material Output');transparent=nt.nodes.new('ShaderNodeBsdfTransparent');mix=nt.nodes.new('ShaderNodeMixShader');mix.inputs[0].default_value=.32 if i!=3 else .66;nt.links.new(p.outputs[0],mix.inputs[1]);nt.links.new(transparent.outputs[0],mix.inputs[2]);nt.links.new(mix.outputs[0],out.inputs['Surface'])
 return stats,(floors,lift,entry,mats)

def cutaway(data):
 floors,lift,entry,mats=data;con,wall,tile,wood,metal,black,blue,warning,paper=mats
 s=bpy.data.scenes.new('Разрез / Вход, квартиры и офисы');w,d,h=16,13,3.25
 def add(name,mesh,loc=(0,0,0),sz=(1,1,1)):
  o=bpy.data.objects.new(name,mesh);s.collection.objects.link(o);o.location=loc;o.scale=sz;return o
 for i,n in enumerate((3,1,0)):
  add(f'{i+1} этаж / '+floors[n].name,floors[n],(0,0,i*h),(w,d,h))
 add('Кабина на жилом этаже',lift,(0,0,h),(w,d,h));add('Входные створки',entry,(0,0,0),(w,d,h))
 g=Kit();glass=mat('Разрез / сколотое стекло',(.18,.47,.43),.19,.25);trans=glass.node_tree.nodes.get('Principled BSDF');trans.inputs['Alpha'].default_value=.53
 for j in range(3):
  for x in (-8,8):
   g.box(x,0,j*h-.07,.27,d,.25,con)
   for y in (-6.4,-3.8,-1.2,1.4,4,6.45):g.box(x,y,j*h+h*.5,.25,.18,h,wall)
   if x<0:
    for y in (-3.8,-1.2,1.4,4):
     g.box(x,y+1.28,j*h+.31,.19,2.56,.58,con)
     g.add([(x,y+.1,j*h+.63),(x,y+1.37,j*h+.63),(x,y+.37,j*h+2.08)],[(0,1,2)],glass)
     g.add([(x,y+1.78,j*h+.63),(x,y+2.5,j*h+.63),(x,y+2.38,j*h+1.45)],[(0,1,2)],glass)
  for x in (-8,-5.3,-2.65,0,2.65,5.3,8):g.box(x,6.45,j*h+h*.5,.21,.26,h,wall)
  g.box(0,6.45,j*h+.25,16,.22,.5,con)
  for x in (-6,-2,2,6):g.box(x,6.43,j*h+1.34,3.7,.055,1.57,glass)
 for x in (-7.9,7.9):g.box(x,-6.46,4.8,.34,.38,9.8,con)
 g.box(0,-7.83,-.24,4.7,2.52,.34,con);g.box(0,-9.04,-.43,5.1,.47,.34,con);g.box(0,-9.42,-.61,5.5,.31,.32,con)
 for j in range(30):
  r=random.Random(j+991);x=r.uniform(-7.6,7.6);y=r.uniform(-7,-6.20);u=r.uniform(.06,.22);g.add([(x,y,.027),(x+u,y+u*.5,.035),(x+u*.53,y+u*1.2,.031)],[(0,1,2)],glass)
 add('Разрез фасада / битые окна',g.mesh('Разобранный фасад'))
 g=Kit();ground=mat('Разрез / фон',(.081,.125,.127),.84);g.box(0,0,-.785,200,200,.14,ground);add('Фон',g.mesh('Плоскость фона'))
 def aim(o,at):o.rotation_euler=(Vector(at)-o.location).to_track_quat('-Z','Y').to_euler()
 def cam(name,loc,target,lens):
  d=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;aim(o,target);d.lens=lens;return o
 s.camera=cam('Камера / 3 этажа',(-23,-32,23),(0,0,4.2),50)
 cam('Камера / квартира',(2,-8.3,7.7),(1,2.1,5.1),31)
 def light(name,loc,target,power,size,color):
  d=bpy.data.lights.new(name,'AREA');o=bpy.data.objects.new(name,d);s.collection.objects.link(o);o.location=loc;aim(o,target);d.energy=power;d.shape='DISK';d.size=size;d.color=color
 light('Основной свет',(-12,-14,22),(0,0,3),4900,11,(1,.89,.72));light('Холодный контур',(10,6,16),(0,0,4),4500,12,(.58,.85,1));light('Свет в разрезе',(2,-15,7),(0,0,4),1750,10,(.84,.93,1))
 s.world=bpy.data.worlds.new('Свет для разреза');s.world.use_nodes=True;s.world.node_tree.nodes.get('Background').inputs[0].default_value=(.27,.37,.40,1);s.world.node_tree.nodes.get('Background').inputs[1].default_value=.55
 s.render.engine='CYCLES';s.cycles.samples=24;s.cycles.use_denoising=True;s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=1400;s.render.resolution_y=1030;s.render.resolution_percentage=85;s.view_settings.view_transform='AgX';s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=94;s.render.filepath='//Interiors-Cutaway.jpg';return s
