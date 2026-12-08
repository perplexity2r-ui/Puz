import bpy, math, random, os
from PIL import Image, ImageDraw, ImageFilter
from mathutils import Vector
os.chdir(os.path.dirname(os.path.abspath(__file__)))
r=random.Random(29)
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
def material(name, rgb, textured=False):
 m=bpy.data.materials.new(name);m.diffuse_color=(*[c/255 for c in rgb],1);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Roughness'].default_value=.91
 if textured:
  size=512;noise=Image.effect_noise((size,size),34).convert('L'); low=Image.effect_noise((32,32),42).resize((size,size),Image.Resampling.BICUBIC); mask=Image.effect_noise((8,8),43).resize((size,size),Image.Resampling.BICUBIC); a=Image.new('RGB',(size,size));a.putdata([tuple(max(0,min(255,int(c+(n-128)*.26+(l-128)*.56+(q-128)*.48))) for c in rgb) for n,l,q in zip(noise.getdata(),low.getdata(),mask.getdata())]);d=ImageDraw.Draw(a)
  for i in range(28):
   x=r.randrange(size); y=r.randrange(size); ink=tuple(max(0,c-r.randrange(17,60)) for c in rgb);d.line([(x,y),(x+2,y+15),(x-4,y+39),(x-2,y+73)],fill=ink,width=r.choice([1,2,5]))
  f=name+'.jpg';a.save(f,quality=87);im=bpy.data.images.load(os.path.abspath(f));im.pack();n=m.node_tree.nodes.new('ShaderNodeTexImage');n.image=im;m.node_tree.links.new(n.outputs['Color'],p.inputs['Base Color'])
 return m
con=material('concrete',(183,188,166),True);dark=material('weathered',(107,122,111),True);rust=material('rust',(174,100,82),True);road=material('asphalt',(96,111,108),True);leaf=material('moss',(86,126,68),True);window=material('glass',(34,51,57));frame=material('trim',(129,149,139));white=material('marking',(214,210,182));skin=material('skin',(170,112,83));coat=material('jacket',(34,102,106),True);black=material('hair',(28,35,40));
def group(n):
 g=bpy.data.objects.new(n,None);bpy.context.collection.objects.link(g);return g
def cube(g,n,xyz,d,m,rot=0):
 bpy.ops.mesh.primitive_cube_add(size=1,location=xyz);o=bpy.context.object;o.name=n;o.parent=g;o.scale=d;o.rotation_euler.y=rot;o.data.materials.append(m);return o
def blob(g,n,p,s,m):
 bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=1,location=p);o=bpy.context.object;o.name=n;o.parent=g;o.scale=s;o.data.materials.append(m);return o
def beam(g,a,b,width,m,n='Стойка'):
 a,b=Vector(a),Vector(b);o=cube(g,n,(a+b)/2,(width,width,(b-a).length),m);o.rotation_euler=(b-a).to_track_quat('Z','Y').to_euler();return o
# Coordinates: Blender Z up; Y points into the street.
g=group('Tower');cube(g,'Монолит', (0,0,-17),(1,.999,34),dark)
for floors in range(9):
 z=-2-floors*3.6
 for j in range(5):
  x=(j-2)*.177
  cube(g,'Панель', (x,-.5003,z),(.175,.009,3.55),con if (j+floors)%5==0 else dark)
  if (floors+j)%4!=0:
   cube(g,'Оконная ниша',(x,-.508,z-.2),(.12,.015,1.47),window);cube(g,'Импост',(x,-.521,z-.2),(.007,.009,1.45),frame)
  cube(g,'Боковая панель',(-.501,x,z),(.009,.175,3.55),con)
  if (j+floors)%3!=0:cube(g,'Боковое окно',(-.512,x,z-.27),(.018,.119,1.52),window)
cube(g,'Крыша',(0,0,.015),(1.02,1.02,.14),con)
for i in range(12):
 x,y=r.uniform(-.47,.47),r.uniform(-.47,.47);blob(g,'Мох',(x,y,.1),(.035+r.random()*.07,.025+r.random()*.055,.08+r.random()*.22),leaf)
q=group('Viaduct');cube(q,'Разбитый пролет',(0,0,-.35),(8.6,4.7,.6),road,.085);cube(q,'Разметка',(-1,.1,.015),(4.8,.075,.025),white,.085)
for side in [-1,1]:
 y=side*2.25
 beam(q,(-4.1,y,-1.9),(3.7,y,-1.55),.27,rust);beam(q,(-4.2,y,.14),(4,y,.14),.18,con)
 for i in range(6):
  x=-3.9+i*1.42;beam(q,(x,y,-1.7),(x+.64,y,.14),.13,rust)
 for i in range(10):
  x=-4.1+i*.87;beam(q,(x,y,.09),(x,y,.57),.055,frame)
 beam(q,(-4.1,y,.57),(3.7,y,.57),.065,frame)
for i in range(9):
 x=r.uniform(-4,4);y=r.uniform(-2,2);o=cube(q,'Трещина',(x,y,.026),(r.uniform(.14,.95),.03,.022),window,r.random()*.2);o.rotation_euler.z=r.random()*6
s=group('Slab');cube(s,'Карниз',(0,0,-.23),(4.6,4.2,.46),con);cube(s,'Продольный шов',(0,-.2,.004),(4.55,.024,.016),dark)
for i in range(10):
 a=r.uniform(-2.2,2.2);cube(s,'Оголенная арматура',(a,2.24,-.21),(.029,.55,.033),rust,r.uniform(-.2,.2))
c=group('Runner');blob(c,'Куртка',(0,0,1.19),(.224,.132,.28),coat);blob(c,'Голова',(0,.024,1.61),(.116,.107,.143),skin);blob(c,'Волосы',(0,-.018,1.68),(.127,.114,.111),black)
for side in [-1,1]:
 beam(c,(side*.09,0,.99),(side*.115,.036,.51),.135,black);beam(c,(side*.115,.036,.52),(side*.13,.02,.14),.082,skin);blob(c,'Кроссовок',(side*.13,.082,.09),(.074,.146,.067),white);beam(c,(side*.19,0,1.34),(side*.26,-.055,1.1),.095,coat);beam(c,(side*.26,-.055,1.1),(side*.252,.049,.94),.055,skin)
for g in [q,g if False else bpy.data.objects['Tower'],s,c]:
 bpy.ops.object.select_all(action='DESELECT');g.select_set(True)
 for o in g.children:o.select_set(True)
 bpy.ops.export_scene.gltf(filepath=g.name.lower()+'.glb',use_selection=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('City.blend'))
# Arrange source models for inspection in the Blender viewport.
for name,location in {'Tower':(16,0,25),'Viaduct':(3,9,13),'Slab':(11,2,18),'Runner':(11,2,18)}.items():bpy.data.objects[name].location=location
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('City.blend'))
