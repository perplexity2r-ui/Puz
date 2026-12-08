import bpy,math,re,statistics
from mathutils import Vector
from interiors import FACES,key_for

def fit_glazing(scene):
 first={}
 for c in bpy.data.collections['13 / Интерьеры всех зданий'].children:
  f=next((o for o in c.objects if ' / 01 / ' in o.name),None)
  if f:first[c.name]=f
 groups={}
 for o in scene.objects:
  if o.type!='MESH' or not o.data.materials:continue
  m=o.data.materials[0];key=key_for(o)
  if m and re.fullmatch(r'Стекло / [0-4]',m.name) and key in first:groups.setdefault(key,[]).append(o)
 scene.view_layers[0].update();done=set();n=0
 for key,os in groups.items():
  floor=first[key];world=floor.matrix_world;fx,fy,fz=[world.to_3x3().col[i].length for i in range(3)];allpanes=[]
  for o in os:
   if o.data in done:continue
   done.add(o.data);mesh=o.data;xf=world.inverted()@o.matrix_world;iv=xf.inverted();q=[xf@v.co for v in mesh.vertices];f=[tuple(p.vertices) for p in mesh.polygons]
   for j in range(len(f)-5):
    a=f[j];i=a[0]
    if len(a)!=4 or a!=(i,i+3,i+2,i+1) or any(f[j+k]!=tuple(i+t for t in FACES[k]) for k in range(1,6)):continue
    pts=q[i:i+8];lo=Vector(tuple(min(p[k] for p in pts) for k in range(3)));hi=Vector(tuple(max(p[k] for p in pts) for k in range(3)));d=hi-lo;axis=0 if d.x*fx>d.y*fy else 1;dep=1-axis;center=(lo+hi)*.5
    if not (.35<d.z<.84 and abs(center[dep])>.47 and d[dep]<.16):continue
    level=math.floor(center.z);allpanes.append((o,mesh,i,pts,iv,lo,hi,axis,dep,level,center))
  regular=[a for a in allpanes if not a[0].data.materials[0].name.endswith(' / 3')]
  if not regular:regular=allpanes
  if not regular:continue
  h0=statistics.median(a[5].z-a[9] for a in regular);h1=statistics.median(a[6].z-a[9] for a in regular)
  for _,mesh,i,pts,inv,lo,hi,axis,dep,level,center in allpanes:
   # Fit to the sill and lintel of this building's own floor module, with a small seal clearance.
   newlo=lo.copy();newhi=hi.copy();loz=level+h0+.009;hiz=level+h1-.009
   newlo.z=loz;newhi.z=hiz;th=.019/(fx if dep==0 else fy);newlo[dep]=center[dep]-th/2;newhi[dep]=center[dep]+th/2
   sx=fx if axis==0 else fy;gap=min(.011,(hi[axis]-lo[axis])*sx*.045)/sx;newlo[axis]+=gap;newhi[axis]-=gap
   for k,p in enumerate(pts):
    u=Vector(tuple(newlo[a]+(newhi[a]-newlo[a])*(p[a]-lo[a])/max(1e-8,hi[a]-lo[a]) for a in range(3)));mesh.vertices[i+k].co=inv@u
   n+=1
 for mesh in done:mesh.update()
 return n
