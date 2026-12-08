"""Export world space, culled and spatially chunked for the browser renderer."""
import bpy,numpy as np,gzip,struct,json,os,math
from mathutils import Vector
from collections import defaultdict
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));P=os.path.join(ROOT,'drowned-city','Drowned-City.blend');bpy.ops.wm.open_mainfile(filepath=P);s=bpy.context.scene
# Real architecture, vegetation, ruined interchange and damage from the Blender project.
collections=[c for c in s.collection.children if c.name.startswith(('01 /','02 /','03 /','06 /','09 /','10 /','11 /','12 /','14 /','15 /','17 /'))];geometry=[(o,False) for c in collections for o in c.all_objects if o.type=='MESH' and 'Каналы /' not in o.name and not any(m and m.name.startswith('Каналы /') for m in o.data.materials)]
meta=[]
for c in bpy.data.collections['13 / Интерьеры всех зданий'].children:
 levels=[]
 for o in c.objects:
  parts=o.name[len(c.name):].split(' / ')
  if len(parts)>2 and parts[1].isdigit():levels.append((int(parts[1]),o))
 if not levels:continue
 levels.sort(key=lambda p:p[0]);a=levels[0][1].matrix_world;b=levels[-1][1].matrix_world;top=b@Vector((0,0,1));u=a.to_3x3().col[0];v=a.to_3x3().col[1];p=[top.x,top.z,-top.y];scale=[u.length,v.length];safe=[]
 for x,y in [(0,-.34),(.28,-.36),(-.3,-.3),(.33,.30),(-.27,.27),(0,0)]:
  pp=b@Vector((x,y,1));safe.append([round(pp.x,3),round(pp.z,3),round(-pp.y,3)])
 base=a@Vector((0,0,0));meta.append({'name':c.name,'roof':[round(t,3) for t in p],'spawn':safe,'size':[round(z,3) for z in scale],'base':[round(base.x,3),round(base.z,3),round(-base.y,3)]})
 for _,o in levels:geometry.append((o,True))

# Batch by horizontal cells and render layer. Packed positions are in units of 1/40 m.
cache={};groups=defaultdict(list);SZ=44
palette_cache={};stats=defaultdict(int)
def mat_info(m):
 if m in palette_cache:return palette_cache[m]
 name=m.name;rgb=np.array(tuple(m.diffuse_color)[:3],np.float32);layer=1 if name.startswith('Стекло / ') else 2 if name.startswith('Листва / ') else 3 if name.startswith('Интерьер / ') else 0
 if layer==1:rgb=np.array((.12,.255,.266),np.float32)
 if name.startswith('Бетон /'):rgb*=.91
 if layer==2:rgb*=.82
 palette_cache[m]=(np.clip(rgb,0,1),layer);return palette_cache[m]
def small_stones(mesh,p,idx):
 # Roof gravel uses disconnected low-poly icospheres; do not classify slabs or roof fittings.
 parent=list(range(len(p)))
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 for e in mesh.edges:
  a,b=e.vertices;parent[root(a)]=root(b)
 comps=defaultdict(list)
 for j in range(len(p)):comps[root(j)].append(j)
 visual=np.zeros(len(p),dtype=bool)
 for part in comps.values():
  if len(part)!=12:continue
  q=p[part];ext=np.ptp(q,axis=0)
  if q[:,1].min()>4 and max(ext[0],ext[2])<2.05 and ext[1]<1.05:visual[part]=True
 return visual[idx].all(axis=1)
roof_by_name={r['name']:r for r in meta}
sealed=0
def close_trim_seams(mesh,v,M,roof):
 # Overlap narrow masonry trim at its joints; leave wide missing segments open.
 parent=list(range(len(v)))
 def root(i):
  while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
  return i
 for edge in mesh.edges:
  a,b=edge.vertices;parent[root(a)]=root(b)
 parts=defaultdict(list)
 for j in range(len(v)):parts[root(j)].append(j)
 out=None;count=0
 for ids in parts.values():
  if len(ids)!=8:continue
  q=v[ids];lo=q.min(0);hi=q.max(0);mid=(lo+hi)*.5;w=hi-lo;along=int(w[1]>w[0]);across=1-along
  if not(.82<w[along]<5 and .12<w[across]<.38 and .31<w[2]<1.23):continue
  if not np.all(np.minimum(abs(q-lo),abs(q-hi))<.005):continue
  world=M[:3,:3]@mid+M[:3,3]
  if world[2]<roof['base'][1]+2 or world[2]>roof['roof'][1]+2.5:continue
  if out is None:out=v.copy()
  out[ids,along]+=np.sign(q[:,along]-mid[along])*.075
  out[ids,across]+=np.sign(q[:,across]-mid[across])*.035
  count+=1
 return (out if out is not None else v),count
for pos,(o,slabs) in enumerate(geometry):
 m=o.data
 if not len(m.vertices) or not len(m.polygons):continue
 key=(m,slabs)
 if key not in cache:
  v=np.zeros(len(m.vertices)*3,np.float32);m.vertices.foreach_get('co',v);v=v.reshape((-1,3));m.calc_loop_triangles();num=len(m.loop_triangles);idx=np.zeros(num*3,np.int32);m.loop_triangles.foreach_get('vertices',idx);idx=idx.reshape((-1,3));pp=np.empty(num,np.int32);m.loop_triangles.foreach_get('polygon_index',pp);mi=np.empty(len(m.polygons),np.int32);m.polygons.foreach_get('material_index',mi);mi=mi[pp]
  if slabs:
   sel=(pp<24) if 'пробоина' not in m.name else v[idx][:,:,2].max(1)<.004;idx=idx[sel];mi=mi[sel]
  elif m.materials and m.materials[0] and m.materials[0].name.startswith('Стекло / '):
   # A single two-sided pane is enough for a thin piece of glass.
   polys=[tuple(p.vertices) for p in m.polygons];keep=np.ones(len(polys),dtype=bool)
   for j in range(len(polys)-5):
    a=polys[j];i=a[0]
    if len(a)!=4 or a!=(i,i+3,i+2,i+1) or polys[j+1]!=(i+4,i+5,i+6,i+7) or polys[j+5]!=(i+3,i,i+4,i+7):continue
    x=np.linalg.norm(v[i+1]-v[i]);y=np.linalg.norm(v[i+3]-v[i]);k=2 if x>=y else 5
    keep[j:j+6]=False;keep[j+k]=True
   sel=keep[pp];idx=idx[sel];mi=mi[sel]
  cache[key]=(v,idx,mi)
 v,idx,mi=cache[key];M=np.array(o.matrix_world,np.float32)
 roof=roof_by_name.get(o.name.split(' / ')[0]);arch=any(c.name.startswith('01 /') for c in o.users_collection)
 if roof and arch and all(a and a.name.startswith('Бетон /') for a in m.materials):
  v,count=close_trim_seams(m,v,M,roof);sealed+=count
 xyz=v@M[:3,:3].T+M[:3,3];p=xyz[:,[0,2,1]].copy();p[:,2]*=-1
 mname=m.materials[0].name if len(m.materials) and m.materials[0] else ''
 if float(np.mean(p[:,2])) < -78 and (mname.startswith('Алюминий /') or mname in ('Листва / 0','Листва / 3')):continue
 bk=p[idx];keep=bk[:,:,1].max(1)>=-.75
 if not np.any(keep):continue
 idx=idx[keep];mi=mi[keep];bk=bk[keep];center=bk.mean(1);cx=int(np.floor(np.mean(center[:,0])/SZ));cz=int(np.floor(np.mean(center[:,2])/SZ));cell=(cx,cz)
 gravel=small_stones(m,p,idx) if not slabs and any(c.name.startswith('01 /') for c in o.users_collection) and any(a and a.name.startswith('Бетон /') for a in m.materials) else np.zeros(len(idx),dtype=bool)
 soil=any(c.name.startswith('02 /') for c in o.users_collection) and 'Почва и щебень' in o.name
 for k,decor in sorted(set(zip(mi.tolist(),gravel.tolist()))):
  if k>=len(m.materials) or m.materials[k] is None:continue
  rgb,layer=mat_info(m.materials[k]);mask=(mi==k)&(gravel==decor);stats[m.materials[k].name.split(' / ')[0]]+=int(mask.sum());ii=idx[mask];pts=ii.reshape(-1);uniq,rev=np.unique(pts,return_inverse=True);vv=p[uniq];t=rev.reshape((-1,3));c=vv
  # Low-frequency color variation brings some of the Blender material texture to the runtime asset.
  noise=1+.11*np.sin(c[:,0]*.46+c[:,2]*.39)*np.cos(c[:,1]*.54-c[:,2]*.14)+.07*np.sin(c[:,2]*1.27+c[:,1]*.60+c[:,0]*.62)
  if layer==1:noise=noise*.92+.04*np.cos(c[:,0]*.143+c[:,2]*.38+c[:,1]*.29)
  col=np.clip((noise[:,None]*rgb[None,:])*255,0,255).astype(np.uint8)
  if layer==3 and slabs:layer=0
  if layer==0 and (decor or soil):layer=4
  region=(cell+(int(np.mean(center[:,1])//25),)) if layer==3 else cell
  groups[(region,layer)].append((np.round(vv*40).astype('<i2'),col,t.astype(np.uint32)))
 if (pos+1)%1000==0:print(pos+1,'/',len(geometry),flush=True)
parts=[];count=0;verts=0
for (cell,layer),chunks in groups.items():
 ar=[];colors=[];tri=[];st=0
 for v,c,t in chunks:ar.append(v);colors.append(c);tri.append(t+st);st+=len(v)
 v=np.vstack(ar);col=np.vstack(colors);tr=np.vstack(tri).ravel();flag=1 if len(v)>65535 else 0;buftr=tr.astype('<u4' if flag else '<u2');parts.append((struct.pack('<BBHII',layer,flag,0,len(v),len(tr)),v,col,buftr));count+=len(tr)//3;verts+=len(v)
with gzip.open(os.path.join(ROOT,'assets','flooded-city.bin.gz'),'wb',compresslevel=5) as f:
 f.write(struct.pack('<4sI',b'BUBL',len(parts)))
 for head,v,c,t in parts:f.write(head);f.write(v.tobytes());f.write(c.tobytes());f.write(t.tobytes())
with open(os.path.join(ROOT,'assets','city-roofs.json'),'w') as f:json.dump(meta,f,ensure_ascii=False,separators=(',',':'))
print(sorted(stats.items(),key=lambda p:-p[1])[:10]);print('EXPORT:',len(parts),'batches,',verts,'vertices,',count,'triangles,',len(meta),'buildings',flush=True)

print("Masonry trim joints adjusted:",sealed)
