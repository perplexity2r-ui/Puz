import bpy,math,re
from mathutils import Vector
from interiors import key_for

# Open damage volumes are applied to the glazing, not covered by it.
DAMAGE=[('Башня у края',.33,.02,2.05),('Разбитая гостиница',.57,-.10,1.56),('Соседний корпус',.66,.09,1.65),('Сад над каналом',.34,-.04,1.39),('Светлый корпус',.59,-.05,1.8),('Небоскрёб 02',.46,.11,2.0),('Небоскрёб 04',.33,.05,2.9),('Небоскрёб 07',.48,-.14,2.4),('Небоскрёб 09',.55,.11,1.92),('Небоскрёб 11',.37,-.13,2.03),('Центральный корпус 01',.45,.06,1.43),('Центральный корпус 04',.51,-.09,1.48),('Корпус в отмеченной зоне 02',.50,.04,1.55)]

def oval(x,z,w,h):
 q=[(x+math.cos(i*math.tau/12)*w,z+math.sin(i*math.tau/12)*h) for i in range(12)]
 return [(Vector((d-b,0,a-c)),(d-b)*a+(a-c)*b) for (a,b),(c,d) in zip(q,q[1:]+q[:1])]

def subtract(poly,planes):
 q=poly;rest=[]
 for n,D in planes:
  if len(q)<3:break
  ii=[];oo=[];a=q[-1];va=n.dot(a)-D
  for b in q:
   vb=n.dot(b)-D
   if (va>1e-8)!=(vb>1e-8):
    p=a.lerp(b,va/(va-vb));ii.append(p);oo.append(p)
   (oo if vb>1e-8 else ii).append(b);a,va=b,vb
  if len(oo)>=3:rest.append(oo)
  q=ii
 return rest

def rebuild(scene):
 label='15 / Цельное остекление этажей';old=bpy.data.collections.get(label)
 if old:
  for o in list(old.objects):bpy.data.objects.remove(o,do_unlink=True)
  bpy.data.collections.remove(old)
 col=bpy.data.collections.new(label);scene.collection.children.link(col)
 interior=bpy.data.collections['13 / Интерьеры всех зданий'];scene.view_layers[0].update();damage={k:(i,f,x,r) for i,(k,f,x,r) in enumerate(DAMAGE)};n=0
 # Remove the old individual panes and façade mullions, but not load-bearing concrete or interior frames.
 old_count=0
 for o in list(scene.objects):
  if o.type!='MESH' or not o.data.materials or not o.data.materials[0]:continue
  m=o.data.materials[0].name
  if not (re.fullmatch(r'Стекло / [0-4]',m) or m.startswith('Алюминий /')):continue
  if not any(c.name.startswith(('01 /','06 /','09 /','10 /','11 /','12 /')) for c in o.users_collection):continue
  bpy.data.objects.remove(o,do_unlink=True);old_count+=1
 m=bpy.data.materials['Стекло / 1'];cache={}
 for c in interior.children:
  floors=sorted((int(k[1]),o) for o in c.objects if len(k:=o.name[len(c.name):].split(' / '))>2 and k[1].isdigit())
  if not floors:continue
  frame=floors[0][1].matrix_world.copy();N=len(floors);dam=damage.get(c.name);broken=[];right=[]
  if dam:
   j,frac,sx,rz=dam;center=max(2.3,N*frac);edge=max(2.15,min(N-1.25,center+(rz*.72 if j%2==0 else -rz*.57)));tall=c.name.startswith('Небоскрёб')
   broken=[(oval(sx,center,(.225 if tall else .265)*1.105,rz*1.103),center-rz*1.11,center+rz*1.11),(oval(.48,edge,(.205 if tall else .225)*1.105,rz*1.103),edge-rz*1.11,edge+rz*1.11)]
   # At the corner the missing concrete reaches part-way along the adjoining elevation.
   right=[(oval(-.47,edge,.222,rz*.96),edge-rz,edge+rz)]
  if not dam and N in cache:mesh=cache[N]
  else:
   v=[];p=[];a=.515
   door=[(Vector((1,0,0)),.082),(Vector((-1,0,0)),.082),(Vector((0,0,1)),1.805),(Vector((0,0,-1)),-1.001)]
   for f in range(N):
    lo=f+.012;hi=f+.984
    for side,coords in enumerate([((-a,-a),(a,-a)),((a,-a),(a,a)),((a,a),(-a,a)),((-a,a),(-a,-a))]):
     (x,y),(xx,yy)=coords
     if side==1:
      # Clip in an auxiliary coordinate system (horizontal axis is Y on this face).
      faces=[[Vector((y,x,lo)),Vector((yy,xx,lo)),Vector((yy,xx,hi)),Vector((y,x,hi))]]
      cuts=[pl for pl,A,B in right if lo<B and hi>A]
     else:
      faces=[[Vector((x,y,lo)),Vector((xx,yy,lo)),Vector((xx,yy,hi)),Vector((x,y,hi))]]
      cuts=[pl for pl,A,B in broken if lo<B and hi>A] if side==0 else []
      if f==1 and side==0:cuts=[door,*cuts]
     for pl in cuts:faces=[q for pane in faces for q in subtract(pane,pl)]
     for pane in faces:
      if side==1:pane=[Vector((b.y,b.x,b.z)) for b in pane]
      idx=len(v);v.extend(pane);p.append(tuple(range(idx,idx+len(pane))))
   mesh=bpy.data.meshes.new('Стеклянные ленты / '+(c.name if dam else f'{N} этажей'));mesh.from_pydata(v,[],p);mesh.materials.append(m);mesh.update()
   if not dam:cache[N]=mesh
  o=bpy.data.objects.new(c.name+' / цельные стеклянные ленты',mesh);col.objects.link(o);o.matrix_world=frame;n+=1
 print('Continuous glazing:',n,'buildings;',old_count,'old pane/mullion objects removed',flush=True)
