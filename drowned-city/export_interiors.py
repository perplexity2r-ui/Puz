"""Compact shared meshes and transforms for the browser interiors."""
import bpy,gzip,struct,os,numpy as np
from mathutils import Matrix
from collections import defaultdict
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));bpy.ops.wm.open_mainfile(filepath=os.path.join(ROOT,'drowned-city','Drowned-City.blend'));s=bpy.context.scene
K=Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)));buildings=defaultdict(list);count=0
for c in bpy.data.collections['13 / Интерьеры всех зданий'].children:
 for o in c.objects:
  if o.type!='MESH':continue
  w=K@o.matrix_world
  if w.translation.y < -3.:continue
  buildings[o.data].append(w);count+=1
def stitch_stairs(mesh,coords):
 # Templates use normalized building coordinates; edits apply to the mesh and collider together.
 parent=list(range(len(coords)))
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 for edge in mesh.edges:
  a,b=edge.vertices;parent[root(a)]=root(b)
 parts=defaultdict(list)
 for i in range(len(coords)):parts[root(i)].append(i)
 fixed=0
 for ids in parts.values():
  if len(ids)!=8:continue
  q=coords[ids];lo=q.min(0);hi=q.max(0);x,y,z=(lo+hi)*.5;dx,dy,dz=hi-lo
  match=lambda a,b:abs(a-b)<.0004
  if match(dy,.027) and match(dz,.058) and (match(x,-.008) or match(x,.145)):
   # Solid risers and slightly overlapping tread joints, without raising the tread itself.
   coords[np.array(ids)[q[:,2]<z],2]-=.038
   coords[ids,1]+=np.sign(q[:,1]-y)*.0035
   fixed+=1
  elif (match(x,.0675) and match(y,.2765) and match(z,.49)) or (match(x,.1485) and match(y,.0525) and match(z,.975)):
   coords[ids,1]+=np.sign(q[:,1]-y)*.012
   coords[np.array(ids)[q[:,2]<z],2]-=.026
   fixed+=1
 return fixed
def stair_waists():
 # A continuous sloping slab under each flight, tied into both landings.
 for x,w,y0,y1,z0,z1 in [(-.008,.122,.052,.269,-.002,.465),(.145,.126,.055,.270,.947,.508)]:
  yield prism(x,w,y0,y1,z0,z1,.112),(.30,.33,.32)
 for x,y0,y1,z0,z1 in [(-.066,.053,.264,.246,.720),(.205,.056,.269,1.194,.755)]:
  yield prism(x,.015,y0,y1,z0,z1,.023),(.19,.29,.29)
def prism(x,w,y0,y1,z0,z1,depth):
 return np.array([(x+sx*w*.5,y,z-dz) for dz in (depth,0) for sx,y,z in [(-1,y0,z0),(1,y0,z0),(1,y1,z1),(-1,y1,z1)]],dtype=np.float32)
prism_tri=np.array([0,3,2,0,2,1,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7],dtype=np.uint16)
stair_parts=0
with gzip.open(os.path.join(ROOT,'assets','city-interiors.bin.gz'),'wb',compresslevel=6) as f:
 f.write(struct.pack('<4sI',b'ROOM',len(buildings)))
 for m,ts in buildings.items():
  m.calc_loop_triangles();vv=np.empty(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',vv);vv=vv.reshape(-1,3);fixed=stitch_stairs(m,vv);stair_parts+=fixed;slots=[tuple(v.diffuse_color)[:3] if v else (.4,.4,.4) for v in m.materials];vs=[];cs=[];idx=[];off=0
  tri=np.empty(len(m.loop_triangles)*3,np.int32);m.loop_triangles.foreach_get('vertices',tri);tri=tri.reshape(-1,3);pi=np.empty(len(tri),np.int32);m.loop_triangles.foreach_get('polygon_index',pi);mi=np.empty(len(m.polygons),np.int32);m.polygons.foreach_get('material_index',mi)
  floor=not m.name.startswith(('Наружный вход','Кабина лифта'));slab=(pi<24) if floor and 'пробоина' not in m.name else ((vv[tri][:,:,2].max(1)<.004) if floor else np.zeros(len(tri),dtype=bool));ms=mi[pi];keep=~slab;tri=tri[keep];ms=ms[keep]
  for jj,col in enumerate(slots):
   arr=tri[ms==jj]
   if not len(arr):continue
   indices,remap=np.unique(arr.reshape(-1),return_inverse=True);pv=vv[indices];vs.append(pv);cs.append(np.tile((np.clip(col,0,1)*255).astype(np.uint8),(len(pv),1)));idx.append(remap+off);off+=len(pv)
  if fixed>=18:
   for points,color in stair_waists():
    vs.append(points);cs.append(np.tile((np.array(color)*255).astype(np.uint8),(8,1)));idx.append(prism_tri+off);off+=8
  tv=np.vstack(vs).astype('<f4');colors=np.vstack(cs).astype('u1');indices=np.concatenate(idx).astype('<u2');assert len(tv)<65536
  f.write(struct.pack('<III',len(tv),len(indices),len(ts)));f.write(tv.tobytes());f.write(colors.tobytes());f.write(indices.tobytes());f.write(np.array([np.array(t).T.ravel() for t in ts],dtype='<f4').tobytes())
print('Interior export:',len(bpy.data.collections['13 / Интерьеры всех зданий'].children),'buildings,',count,'instances,',len(buildings),'meshes')

print("Stair components adjusted:",stair_parts)
