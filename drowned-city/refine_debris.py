import bpy,math,random
from mathutils import Vector,Matrix
from interiors import Kit,mat,FACES,UNIT

def refine(scene):
 collection=bpy.data.collections['14 / Обвалы на рёбрах'];R=random.Random(4482)
 face=mat('Обломки / пыльная поверхность плиты',(.41,.44,.38),.88);edge=mat('Обломки / сколотый бетон',(.26,.30,.27),.95);aggregate=mat('Обломки / открытый заполнитель',(.10,.13,.112),.95);rebar=bpy.data.materials.get('Сталь / ржавчина')
 for m,a,b in [(face,(.24,.29,.255,1),(.50,.50,.43,1)),(edge,(.13,.155,.13,1),(.43,.44,.38,1)),(aggregate,(.07,.09,.07,1),(.21,.23,.18,1))]:
  n=m.node_tree.nodes;l=m.node_tree.links;shader=n.get('Principled BSDF');coord=n.new('ShaderNodeTexCoord');noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=34;noise.inputs['Detail'].default_value=5;vor=n.new('ShaderNodeTexVoronoi');vor.inputs['Scale'].default_value=27;l.new(coord.outputs['Object'],noise.inputs['Vector']);l.new(coord.outputs['Object'],vor.inputs['Vector']);r=n.new('ShaderNodeValToRGB');r.color_ramp.elements[0].position=.30;r.color_ramp.elements[0].color=a;r.color_ramp.elements[1].position=.70;r.color_ramp.elements[1].color=b;l.new(noise.outputs['Fac'],r.inputs[0]);l.new(r.outputs[0],shader.inputs['Base Color']);bump=n.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.43;bump.inputs['Distance'].default_value=.07;l.new(vor.outputs['Distance'],bump.inputs['Height']);l.new(bump.outputs[0],shader.inputs['Normal'])
 def tube(k,path,r):
  for a,b in zip(path,path[1:]):
   d=(b-a);Q=d.to_track_quat('Z','Y');verts=[]
   for p in (a,b):
    for j in range(6):
     t=j*math.tau/6;verts.append(p+Q@Vector((math.cos(t)*r,math.sin(t)*r,0)))
   k.add(verts,[(0,5,4,3,2,1),(6,7,8,9,10,11)]+[(j,(j+1)%6,(j+1)%6+6,j+6) for j in range(6)],rebar)
 scene.view_layers[0].update()
 for o in list(collection.objects):
  if o.type!='MESH':continue
  floating='парящие плиты' in o.name;water='обломки над водой' in o.name;mesh=o.data;world=o.matrix_world.copy();V=[world@v.co for v in mesh.vertices];k=Kit();F=[tuple(p.vertices) for p in mesh.polygons];chunks=[]
  for j in range(len(F)-4):
   p=F[j];i=p[-1]
   if p==(i+3,i+2,i+1,i) and F[j+1]==(i,i+1,i+4):chunks.append(V[i:i+5])
  for i,P in enumerate(chunks):
   if floating and i not in (0,1,3,5,8):continue
   ctr=sum(P,Vector())/len(P);span=max((a-b).length for a in P for b in P)
   if water:ctr.z=max(-.52,min(.10,ctr.z-.17))
   yaw=R.uniform(-math.pi,math.pi);pitch=R.uniform(-.47,.50) if floating else R.uniform(-.74,.74) if water else R.uniform(-.23,.28);q=Matrix.Rotation(yaw,3,'Z')@Matrix.Rotation(pitch,3,'Y')@Matrix.Rotation(R.uniform(-.27,.27),3,'X');w=span*R.uniform(.82,1.02);d=w*R.uniform(.37,.65);h=min(.39,max(.10,w*R.uniform(.085,.14)))
   if not floating and not water:w*=.62;d*=.72
   if floating and i==0:w*=.83;d*=.83
   # Jagged but flat across the old screed surface. Broken edges are layered, not pointed.
   outline=[(-.49,-.34),(-.30,-.47),(.03,-.46),(.17,-.26),(.42,-.38),(.5,-.07),(.24,.13),(.34,.32),(-.02,.46),(-.32,.30),(-.53,.14)];local=[];N=len(outline)
   for band in range(3):
    for x,y in outline:
     base=( -.52, -.21,.46)[band]*h;grow=(.94,.99,1.)[band];local.append(Vector((x*w*grow+R.uniform(-.035,.035)*w,y*d*grow+R.uniform(-.043,.043)*d,base+R.uniform(-.09,.09)*h)))
   vertices=[ctr+q@p for p in local];k.add(vertices,[tuple(range(2*N,3*N))],face);k.add(vertices,[tuple(reversed(range(N)))],edge)
   for j in range(N):
    a=(j+1)%N;k.add([vertices[t] for t in (j,a,a+N,j+N)],[(0,1,2,3)],aggregate if j%3==0 else edge);k.add([vertices[t] for t in (j+N,a+N,a+2*N,j+2*N)],[(0,1,2,3)],edge)
   if w>.78 and (floating or i%3==0):
    for j in range(R.randint(2,4)):
     frac=(j+.8)/4-.48;aa=Vector((frac*w,-.39*d,-.27*h));bb=aa+Vector((R.uniform(-.01,.04)*w,-R.uniform(.12,.36)*d,-h*.30));cc=bb+Vector((R.uniform(-.16,.07)*w,-R.uniform(.17,.39)*d,-h*.97));tube(k,[ctr+q@v for v in (aa,bb,cc)],min(.014,max(.006,w*.005)))
   if floating and i<4:
    for j in range(5):
     rr=R.uniform(.045,.115)*w;a=ctr+Vector((R.uniform(-1.2,1.2),R.uniform(-.45,.50),R.uniform(-1.0,.40)));k.add([a+Vector((x*rr,y*rr,z*rr*.55)) for x,y,z in UNIT],FACES,edge)
  # Retain only the steel still anchored on the exposed lips, and make it thinner.
  if not floating and not water:
   for j,p in enumerate(mesh.polygons):
    f=F[j];i=f[0];m=mesh.materials[p.material_index]
    if m!=rebar or f!=(i,i+3,i+2,i+1) or len(F)<j+6 or F[j+1]!=(i+4,i+5,i+6,i+7):continue
    v=V[i:i+8];a=sum(v[:4],Vector())*.25;b=sum(v[4:],Vector())*.25;tube(k,[a,b],.010)
  o.data=k.mesh(o.name[:47]+' / слоёный бетон');o.matrix_world=Matrix.Identity(4)
