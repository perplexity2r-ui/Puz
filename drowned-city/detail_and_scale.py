import bpy,math,random
from mathutils import Matrix
from interiors import Kit,mat

def upgrade(scene):
 if scene.get('world_scale_125'):return
 steel=mat('Интерьер / фурнитура',(.28,.31,.28),.55,.3);paper=mat('Интерьер / пожелтевшие бумаги',(.76,.67,.46));rubber=mat('Интерьер / тёмные провода',(.041,.054,.050));red=mat('Интерьер / красная маркировка',(.55,.12,.07));cyan=mat('Интерьер / аварийный свет',(.22,.64,.41));p=cyan.node_tree.nodes.get('Principled BSDF');p.inputs['Emission Color'].default_value=(.11,.48,.22,1);p.inputs['Emission Strength'].default_value=.65
 def append(m,k):
  v=[v.co.copy() for v in m.vertices];f=[tuple(p.vertices) for p in m.polygons];ids=[p.material_index for p in m.polygons];mats=list(m.materials)
  for q in k.m:
   if q not in mats:mats.append(q)
  ids.extend(mats.index(k.m[i]) for i in k.idx);offset=len(v);v.extend(k.v);f.extend(tuple(i+offset for i in p) for p in k.f);m.clear_geometry();m.from_pydata(v,[],f)
  for q in mats[len(m.materials):]:m.materials.append(q)
  m.polygons.foreach_set('material_index',ids);m.update()
 for j,name in enumerate(('Офис','Жилой этаж','Офис / архив','Вестибюль','Технический этаж')):
  m=bpy.data.meshes.get(name)
  if not m:continue
  k=Kit();r=random.Random(1290+j)
  for x in (-.377,-.155,.035,.255,.401):
   # Reinforced skirting, cable channels and strips of peeling paint.
   k.box(x,-.115,.052,.099,.007,.049,steel);k.box(x,-.111,.89,.079,.006,.025,rubber);k.box(x,-.121,.921,.065,.012,.014,steel)
  for x in (-.43,.43):
   k.box(x,-.116,.37,.021,.014,.132,red);k.box(x,-.114,.454,.013,.014,.045,steel);k.box(x-.006,-.105,.423,.004,.008,.055,rubber)
  for x in (-.305,0,.305):
   k.box(x,-.118,.797,.035,.005,.024,cyan);k.box(x,-.116,.79,.038,.006,.004,steel)
  for x in (-.35,.025,.35):
   k.box(x,-.062,.942,.079,.035,.014,steel);k.box(x,-.067,.932,.054,.017,.011,cyan)
  if j in (0,2):
   for x in (-.39,-.26,-.048,.085,.26,.40):
    k.box(x+.024,-.313,.264,.026,.030,.004,paper,.17*r.choice((-1,1)));k.box(x-.030,-.319,.269,.012,.017,.013,steel);k.box(x+.021,-.30,.275,.008,.007,.023,red)
    k.box(x+.042,-.315,.10,.014,.023,.179,rubber);k.box(x+.039,-.314,.19,.017,.024,.008,steel)
  elif j==1:
   for x in (-.35,.35):
    k.box(x+.073,-.32,.105,.034,.032,.21,steel);k.box(x+.073,-.32,.222,.017,.016,.026,paper);k.box(x-.034,-.34,.237,.037,.022,.017,paper)
   k.box(.035,-.21,.183,.021,.019,.008,rubber);k.box(.322,.202,.30,.016,.011,.009,paper)
  elif j==3:
   for x in (-.397,-.365,-.333):
    k.box(x,.063,.56,.031,.013,.077,steel);k.box(x,.055,.567,.011,.003,.007,paper)
  else:
   for x in (-.42,-.35,.22,.35):k.box(x,-.434,.22,.045,.038,.43,steel);k.box(x,-.407,.34,.034,.009,.037,warning if False else red)
  for _ in range(26):
   x=r.uniform(-.46,.46);y=r.choice((r.uniform(-.44,-.18),r.uniform(.315,.45)));k.box(x,y,.009,r.uniform(.009,.025),r.uniform(.006,.021),.002,r.choice((paper,rubber,steel)),r.random()*math.tau)
  append(m,k)
 scale=Matrix.Scale(1.25,4);scene.view_layers[0].update();trans={o:o.matrix_world.copy() for o in scene.objects if o.parent is None}
 for o,W in trans.items():
  o.matrix_world=scale@W
  if o.type=='CAMERA':o.data.clip_start*=1.25;o.data.clip_end*=1.25
 scene['world_scale_125']=1.25
 print('Масштаб 1.25 применён к',len(trans),'объектам; пять схем интерьеров детализированы',flush=True)
