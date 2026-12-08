import bpy,os,math
from mathutils import Vector
p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Drowned-City.blend');bpy.ops.wm.open_mainfile(filepath=p);s=bpy.context.scene
h='Разбитая гостиница / ';soil=bpy.data.objects[h+'Почва и щебень'];roof=38.94;centers=[]
for i in range(0,len(bpy.data.meshes[h+'Почва и щебень'].vertices),8):
 v=[soil.matrix_world@p.co for p in bpy.data.meshes[h+'Почва и щебень'].vertices[i:i+8]]
 x=sum(v,Vector())/8;rx=(max(a.x for a in v)-min(a.x for a in v))*.5;ry=(max(a.y for a in v)-min(a.y for a in v))*.5;centers.append((x,rx,ry))
# Clear the central north-south run; choose nearby sites without packing trees into each other.
lanes=[(-1.12,5.91,-10.05,8.13),(-2.95,6.7,-10.92,-5.82)];taken=[];moves=[]
def overlaps(c,rx,ry):return any(c.x+rx>a and c.x-rx<b and c.y+ry>d and c.y-ry<e for a,b,d,e in lanes)
for c,rx,ry in centers:
 if not overlaps(c,max(rx,1.05),max(ry,1.05)):taken.append(c)
for c,rx,ry in centers:
 if not overlaps(c,max(rx,1.05),max(ry,1.05)):moves.append(Vector());continue
 candidates=[]
 for x in (-9.7,-8,-6.8,-5.4,-4,-2.7,7.6,9,10.6,12):
  for y in (-11,-9.5,-7.3,-5.2,-2.7,-.3,2.3,4.7,6.75):
   q=Vector((x,y,c.z));sep=min(((q-a).length for a in taken),default=99)
   if not overlaps(q,max(rx,1.58),max(ry,1.58)) and sep>2.6:candidates.append(((q-c).length-.11*min(sep,6),q))
 if not candidates:raise ValueError('No free planter position')
 q=min(candidates,key=lambda x:x[0])[1];taken.append(q);moves.append(q-c)
print('Planters kept whole and relocated:',sum(bool(x.length) for x in moves))
for mat in [f'Листва / {i}' for i in range(5)]+['Почва и щебень','Сталь / ржавчина.001']:
 tag=h+mat;obj=bpy.data.objects[tag];orig=bpy.data.meshes[tag];dst=obj.data;W=obj.matrix_world.copy();inv=W.inverted();iv=inv.to_3x3();v=[];faces=[]
 def copy_part(mesh,polys,delta):
  ids={};d=iv@delta
  for f in polys:
   poly=[]
   for i in f.vertices:
    if i not in ids:ids[i]=len(v);v.append(mesh.vertices[i].co+d)
    poly.append(ids[i]);
   faces.append(poly)
 copy_part(dst,[f for f in dst.polygons if min((W@dst.vertices[i].co).z for i in f.vertices)<roof-.06],Vector())
 adj=[[] for _ in orig.vertices]
 for e in orig.edges:a,b=e.vertices;adj[a].append(b);adj[b].append(a)
 seen=set();groups={};owner={}
 for j in range(len(adj)):
  if j in seen:continue
  todo=[j];seen.add(j);ids=[]
  while todo:
   k=todo.pop();ids.append(k)
   for m in adj[k]:
    if m not in seen:seen.add(m);todo.append(m)
  pts=[W@orig.vertices[k].co for k in ids]
  if min(p.z for p in pts)<roof-.06:continue
  c=sum(pts,Vector())/len(pts);n=min(range(len(centers)),key=lambda i:(c.xy-centers[i][0].xy).length);dist=(c.xy-centers[n][0].xy).length;move=moves[n] if dist<2.9 or not mat.startswith('Листва') else Vector()
  if not move.length and mat.startswith('Листва') and dist>=2.9 and overlaps(c,.54,.54):move=Vector((-3.9-c.x if c.x<2 else 7.7-c.x,0,0))
  groups[j]=([],move)
  for k in ids:owner[k]=j
 for poly in orig.polygons:
  if poly.vertices[0] in owner:groups[owner[poly.vertices[0]]][0].append(poly)
 for polys,delta in groups.values():copy_part(orig,polys,delta)
 m=bpy.data.meshes.new(tag+' / целые кусты');m.from_pydata(v,[],faces);m.update();m.materials.append(orig.materials[0]);obj.data=m
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=p,compress=True)
c=s.camera.copy();c.data=s.camera.data.copy();s.collection.objects.link(c);c.location=(21,-16,56);c.rotation_euler=(Vector((1,-1,38.9))-c.location).to_track_quat('-Z','Y').to_euler();c.data.lens=36;s.camera=c;s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_percentage=64;s.cycles.samples=8;s.render.filepath='//Hotel-Roof-Whole-Shrubs.jpg';bpy.ops.render.render(write_still=True)
