import bpy,random,re,statistics
from mathutils import Vector
from interiors import key_for,FACES

def restore_glass(scene):
 level=bpy.data.collections['13 / Интерьеры всех зданий'];first={}
 for c in level.children:
  o=next((o for o in c.objects if ' / 01 / ' in o.name),None)
  if o:first[c.name]=o
 scene.view_layers[0].update();done=set();total=0;remaining=0
 for o in scene.objects:
  if o.type!='MESH' or not o.data.materials:continue
  m=o.data.materials[0]
  if not m or not re.fullmatch(r'Стекло / [0-4]',m.name) or o.data in done:continue
  key=key_for(o);floor=first.get(key)
  if not floor:continue
  mesh=o.data;done.add(mesh)
  tri=[tuple(p.vertices) for p in mesh.polygons if len(p.vertices)==3]
  if len(tri)<2:continue
  mapping=floor.matrix_world.inverted()@o.matrix_world;inv=mapping.inverted();v=[v.co.copy() for v in mesh.vertices];q=[mapping@p for p in v];f=[tuple(p.vertices) for p in mesh.polygons if len(p.vertices)!=3];r=random.Random(mesh.name+'quiet');lens=[]
  for p in f:
   z=[q[i].z for i in p];h=max(z)-min(z)
   if .40<h<.81:lens.append(h)
  height=statistics.median(lens) if lens else (.66 if m.name.endswith('3') else .55)
  for i in range(0,len(tri)-1,2):
   a,b=tri[i:i+2]
   if r.random()<.19:f.extend((a,b));remaining+=1;continue
   u,w=q[a[0]],q[b[1]];d=w-u
   if abs(d.z)>.03 or d.xy.length<.005:f.extend((a,b));remaining+=1;continue
   d.z=0;side=Vector((-d.y,d.x,0)).normalized()*.002;up=Vector((0,0,height));idx=len(v)
   v.extend(inv@p for p in (u-side,w-side,w+side,u+side,u+up-side,w+up-side,w+up+side,u+up+side));f.extend(tuple(idx+j for j in p) for p in FACES);total+=1
  if len(tri)%2:f.append(tri[-1])
  used=sorted({i for p in f for i in p});idx={v:i for i,v in enumerate(used)};mesh.clear_geometry();mesh.from_pydata([v[i] for i in used],[],[tuple(idx[i] for i in p) for p in f]);mesh.update()
 for i in range(5):
  m=bpy.data.materials.get('Стекло / '+str(i));mix=next((n for n in m.node_tree.nodes if n.type=='MIX_SHADER'),None) if m else None
  if mix:mix.inputs[0].default_value=.48 if i!=3 else .50
 # Same mix of intact and damaged panes in the cutaway preview.
 s=next((s for s in bpy.data.scenes if s.name.startswith('Разрез')),None)
 if s:
  o=next(o for o in s.objects if o.name.startswith('Разрез фасада'));mesh=o.data;glass=next(m for m in mesh.materials if 'сколотое стекло' in m.name);gi=list(mesh.materials).index(glass);v=[v.co.copy() for v in mesh.vertices];f=[];idxs=[];tr=[]
  for p in mesh.polygons:
   a=tuple(p.vertices)
   if len(a)==3 and p.material_index==gi and max(v[i].z for i in a)>.5:tr.append(a)
   else:f.append(a);idxs.append(p.material_index)
  for j in range(0,len(tr),2):
   a,b=tr[j:j+2];z=v[a[0]].z;side=round(v[a[0]].x);y1=v[a[0]].y;y2=v[b[1]].y
   if j in (2,10,18):f.extend((a,b));idxs.extend((gi,gi));continue
   n=len(v);v.extend([(side,y1,z),(side,y2,z),(side,y2,z+1.62),(side,y1,z+1.62)]);f.append(tuple(range(n,n+4)));idxs.append(gi)
  mesh.clear_geometry();mesh.from_pydata(v,[],f);mesh.polygons.foreach_set('material_index',idxs);mesh.update()
 return total,remaining
