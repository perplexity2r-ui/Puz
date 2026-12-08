import bpy, math, random, os
red=os.getenv("RED_SUIT")=="1"
suitname="Anime-Brute-Red" if red else "Anime-Brute-Blue"
from mathutils import Vector
b=bpy;b.ops.wm.read_factory_settings(use_empty=True)
def mat(n,c,r=.4,m=0):
 a=b.data.materials.new(n);a.diffuse_color=(*c,1);a.use_nodes=True;p=a.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=r;p.inputs['Metallic'].default_value=m;return a
skin=mat('Тёплая кожа',(.78,.38,.23),.49);blue=mat('Красный костюм' if red else 'Кобальтовый костюм',(.48,.024,.032) if red else (.022,.085,.48),.33,.15);dark=mat('Тёмно-синие вставки',(.009,.015,.045),.32,.15);gold=mat('Золотая отделка',(.83,.43,.07),.25,.63);hair=mat('Чёрные волосы',(.024,.013,.009),.34);lip=mat('Губы',(.35,.105,.063));mouth=mat('Тень рта',(.053,.014,.011));white=mat('Слоновая кость',(.9,.79,.62));iris=mat('Радужка',(.12,.055,.023));floor=mat('Графит',(.036,.044,.063),.58)
def ell(n,p,s,m,vec=None):
 b.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=24,location=p);o=b.context.object;o.name=n;o.scale=s
 if vec is not None:o.rotation_euler=Vector(vec).to_track_quat('Z','Y').to_euler()
 o.data.materials.append(m)
 for f in o.data.polygons:f.use_smooth=True
 return o
def limb(n,a,c,r,d,m):
 a,c=Vector(a),Vector(c);return ell(n,(a+c)/2,(r,d,(c-a).length/2+r*.32),m,c-a)
def join(n,oo,v=.04):
 b.ops.object.select_all(action='DESELECT');
 for o in oo:o.select_set(True)
 b.context.view_layer.objects.active=oo[0];b.ops.object.join();o=b.context.object;o.name=n;b.ops.object.transform_apply(location=False,rotation=True,scale=True);o.data.remesh_voxel_size=v;b.ops.object.voxel_remesh();s=o.modifiers.new('Сглаживание скульптуры','SMOOTH');s.factor=.9;s.iterations=5;b.ops.object.modifier_apply(modifier=s.name)
 for f in o.data.polygons:f.use_smooth=True
 return o
def curve(n,pts,r,m):
 c=b.data.curves.new(n,'CURVE');c.dimensions='3D';c.bevel_depth=r;c.bevel_resolution=4;s=c.splines.new('BEZIER');s.bezier_points.add(len(pts)-1)
 for p,co in zip(s.bezier_points,pts):p.co=co;p.handle_left_type=p.handle_right_type='AUTO'
 o=b.data.objects.new(n,c);b.context.collection.objects.link(o);o.data.materials.append(m);return o
torso=join('Костюм · торс',[ell('Живот',(0,-.18,3.68),(1.37,1.03,1.1),blue),ell('Грудная клетка',(0,.02,4.46),(1.28,.77,.9),blue),ell('Таз',(0,.09,2.87),(.98,.67,.57),blue),*[ell('Грудь',(s*.56,-.42,4.62),(.69,.48,.47),blue) for s in [-1,1]]]);ell('Плавки',(0,.015,2.81),(1.03,.72,.49),dark);ell('Золотая пряжка',(0,-.697,3.02),(.29,.085,.104),gold)
for s in [-1,1]:
 join('Рука '+str(s),[ell('Дельта',(s*1.21,-.005,4.72),(.54,.52,.56),skin),limb('Плечо',(s*1.38,.02,4.56),(s*1.72,.025,3.98),.39,.43,skin),limb('Предплечье',(s*1.71,.015,4.04),(s*1.85,-.23,3.29),.32,.35,skin),ell('Кулак',(s*1.87,-.28,3.18),(.29,.29,.34),skin),ell('Большой палец',(s*1.69,-.47,3.25),(.13,.15,.20),skin)],.027)
 for i in range(3):
  z=3.04+i*.104;curve('Сгиб пальца',[(s*1.77,-.54,z),(s*1.92,-.563,z-.018),(s*2.02,-.50,z+.014)],.012,lip)
 join('Нога '+str(s),[limb('Бедро',(s*.69,.04,2.67),(s*.82,-.13,1.68),.61,.62,skin),ell('Колено',(s*.82,-.15,1.55),(.39,.43,.39),skin),limb('Голень',(s*.82,-.055,1.49),(s*.88,.05,.44),.38,.41,skin)],.035)
 join('Сапог '+str(s),[ell('Голенище',(s*.88,.035,.55),(.35,.39,.48),dark),ell('Ступня',(s*.90,-.21,.245),(.39,.65,.24),dark)],.03)
 curve('Золотая лямка',[(s*.79,-.51,4.94),(s*.88,-.32,5.19),(s*.97,-.04,5.26),(s*.97,.29,5.12),(s*.87,.52,4.98)],.084,gold)
join('Голова и шея',[ell('Шея',(0,0,5.18),(.56,.5,.44),skin),ell('Череп',(0,-.02,5.64),(.438,.403,.50),skin),ell('Челюсть',(0,-.22,5.45),(.377,.307,.274),skin),ell('Подбородок',(0,-.27,5.34),(.28,.24,.18),skin),ell('Нос',(0,-.455,5.64),(.112,.151,.135),skin),*[ell('Щека',(s*.219,-.335,5.55),(.16,.16,.16),skin) for s in [-1,1]],*[ell('Ухо',(s*.418,-.015,5.58),(.092,.104,.157),skin) for s in [-1,1]]],.016)
for s in [-1,1]:
 ell('Веко',(s*.168,-.394,5.718),(.135,.079,.066),lip);ell('Глаз',(s*.168,-.447,5.718),(.116,.039,.049),white);ell('Радужка',(s*.148,-.475,5.716),(.043,.015,.043),iris);ell('Зрачок',(s*.148,-.483,5.716),(.015,.008,.018),hair)
 curve('Тяжёлая бровь',[(s*.06,-.454,5.767),(s*.17,-.438,5.808),(s*.28,-.372,5.797)],.035,hair)
 ell('Ноздря',(s*.065,-.562,5.587),(.028,.02,.018),lip)
curve('Ухмылка',[(-.245,-.43,5.511),(-.12,-.504,5.454),(.04,-.526,5.444),(.19,-.469,5.481),(.24,-.434,5.525)],.031,mouth)
curve('Видимые зубы',[(-.156,-.503,5.477),(-.025,-.544,5.458),(.112,-.513,5.474),(.175,-.48,5.496)],.012,white)
ell('Основа причёски',(0,.04,5.923),(.438,.386,.233),hair);random.seed(17)
for i in range(12):
 x=(i-5.5)*.063;z=6.085+.045*math.cos(x*6);curve('Зачёсанная прядь',[(x,.25,z-.065),(x-.05,.03,z+.04),(x-.081,-.20,z-.015),(x+.012,-.347,5.88+.12*abs(x))],.052+random.random()*.02,hair)
curve('Локон',[(-.22,-.32,6.016),(-.30,-.391,5.927),(-.221,-.417,5.859),(-.171,-.42,5.914)],.046,hair)
# Graphic costume seams, layered locks, and highlights for the anime sculpt.
seam=mat('Синие швы',(.035,.15,.42),.4); crease=mat('Тёплые складки',(.43,.16,.08),.52); shine=mat('Блик',(.96,.95,.9),.3); lock=mat('Отблеск прядей',(.090,.047,.027),.46)
for side in [-1,1]:
 curve('Кант сапога '+str(side),[(side*.57,-.077,.64),(side*.65,-.255,.65),(side*.87,-.349,.66),(side*1.10,-.265,.65),(side*1.22,-.057,.64)],.025,gold)
 curve('Нижнее веко',[ (side*.071,-.451,5.705),(side*.154,-.479,5.674),(side*.255,-.442,5.698)],.013,crease)
 curve('Верхнее веко',[ (side*.065,-.461,5.725),(side*.163,-.485,5.759),(side*.270,-.444,5.731)],.017,hair)
 ell('Блик глаза',(side*.148-.014,-.491,5.738),(.012,.008,.012),shine)
 curve('Складка щеки',[(side*.247,-.449,5.531),(side*.265,-.453,5.494),(side*.230,-.466,5.468)],.010,crease)
 curve('Мышечная складка бедра '+str(side),[(side*1.16,-.368,2.28),(side*1.22,-.37,2.11),(side*1.13,-.43,1.96)],.014,crease)
for i in range(5):
 x=(i-2)*.115;curve('Грань пряди',[(x,.16,6.13),(x-.035,-.02,6.167),(x-.076,-.17,6.116)],.012,lock)
# Woven seam color, stored in the torso's vertices: no separate geometry.
base=tuple(blue.diffuse_color)[:3];thread=(.68,.055,.055) if red else (.065,.19,.63)
attr=torso.data.color_attributes.new(name='Ткань и плоские швы',type='FLOAT_COLOR',domain='POINT')
seam_points=[(.74,4.99),(1.03,4.66),(1.14,4.27),(1.19,3.87),(1.00,3.35)]
for v in torso.data.vertices:
 p=torso.matrix_world@v.co;x=abs(p.x);z=p.z;dist=10.
 for (ax,az),(bx,bz) in zip(seam_points,seam_points[1:]):
  dx=bx-ax;dz=bz-az;t=max(0.,min(1.,((x-ax)*dx+(z-az)*dz)/(dx*dx+dz*dz)))
  dist=min(dist,math.hypot(x-ax-t*dx,z-az-t*dz))
 w=max(0.,1.-dist/.055)*max(0.,min(1.,(-p.y-.36)/.18))
 attr.data[v.index].color=(*[a+(c-a)*w for a,c in zip(base,thread)],1.)
node=blue.node_tree.nodes.new('ShaderNodeVertexColor');node.layer_name=attr.name;blue.node_tree.links.new(node.outputs['Color'],blue.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
# Keep just the character selected for easy export from Blender.
model=list(b.context.scene.objects);col=b.data.collections.new('ПЕРСОНАЖ');b.context.scene.collection.children.link(col)
for o in model:
 for c in list(o.users_collection):c.objects.unlink(o)
 col.objects.link(o)
# Editable armature and deterministic skin weights. Decorative pieces follow their own body segment.
arm=b.data.armatures.new('Скелет персонажа'); rig=b.data.objects.new('RIG · анимация',arm);col.objects.link(rig);rig.show_in_front=True;arm.display_type='STICK'
b.ops.object.select_all(action='DESELECT');rig.select_set(True);b.context.view_layer.objects.active=rig;b.ops.object.mode_set(mode='EDIT')
def bone(n,h,t,parent=None,deform=True):
 q=arm.edit_bones.new(n);q.head=h;q.tail=t;q.use_deform=deform
 if parent:q.parent=arm.edit_bones[parent];q.use_connect=(q.head-q.parent.tail).length<.001
bone('Root',(0,0,0),(0,0,.65),deform=False);bone('Pelvis',(0,0,2.56),(0,0,3.20),'Root');bone('Spine',(0,0,3.20),(0,0,4.02),'Pelvis');bone('Chest',(0,0,4.02),(0,0,4.95),'Spine');bone('Neck',(0,0,4.95),(0,0,5.38),'Chest');bone('Head',(0,0,5.38),(0,0,6.13),'Neck')
for side,k in [(-1,'.R'),(1,'.L')]:
 shoulder=(side*1.20,0,4.76);elbow=(side*1.70,.025,4.03);wrist=(side*1.85,-.22,3.37);hip=(side*.68,.045,2.65);knee=(side*.82,-.13,1.59);ankle=(side*.88,.04,.45)
 bone('Clavicle'+k,(0,0,4.84),shoulder,'Chest');bone('UpperArm'+k,shoulder,elbow,'Clavicle'+k);bone('Forearm'+k,elbow,wrist,'UpperArm'+k);bone('Hand'+k,wrist,(side*1.9,-.33,3.06),'Forearm'+k)
 bone('Thigh'+k,hip,knee,'Pelvis');bone('Shin'+k,knee,ankle,'Thigh'+k);bone('Foot'+k,ankle,(side*.9,-.59,.20),'Shin'+k)
b.ops.object.mode_set(mode='OBJECT')
def mix(z,cut,span,low,high):
 t=max(0,min(1,(z-cut+span)/(2*span)));t=t*t*(3-2*t);return [(low,1-t),(high,t)]
def weights(n,x,z):
 k='.R' if x<0 else '.L'
 if n.startswith('Рука'):return mix(z,3.38,.15,'Hand'+k,'Forearm'+k) if z<3.67 else mix(z,4.03,.22,'Forearm'+k,'UpperArm'+k)
 if n.startswith('Нога'):return mix(z,.51,.16,'Foot'+k,'Shin'+k) if z<.85 else mix(z,1.59,.25,'Shin'+k,'Thigh'+k)
 if n.startswith(('Сапог','Кант сапога')):return [('Foot'+k,1)]
 if n.startswith('Мышечная'):return [('Thigh'+k,1)]
 if n.startswith('Сгиб пальца'):return [('Hand'+k,1)]
 if n.startswith('Голова и шея'):return mix(z,5.34,.16,'Neck','Head')
 if n.startswith(('Костюм','Шов костюма')):return mix(z,3.19,.40,'Pelvis','Spine') if z<3.62 else mix(z,4.05,.45,'Spine','Chest')
 if n.startswith(('Плавки','Золотая пряжка')):return [('Pelvis',1)]
 if n.startswith('Золотая лямка'):return [('Chest',1)]
 return [('Head',1)]
for o in model:
 name=o.name
 if o.type=='CURVE':
  b.ops.object.select_all(action='DESELECT');o.select_set(True);b.context.view_layer.objects.active=o;b.ops.object.convert(target='MESH');o=b.context.object
 o.parent=rig;md=o.modifiers.new('Деформация скелетом','ARMATURE');md.object=rig;md.use_deform_preserve_volume=True
 groups={};matrix=o.matrix_world.copy()
 for v in o.data.vertices:
  p=matrix@v.co
  for j,w in weights(name,p.x,p.z):
   if w<.0001:continue
   if j not in groups:groups[j]=o.vertex_groups.new(name=j)
   groups[j].add([v.index],w,'REPLACE')
# Demonstration loop: breathing, shoulder motion and a small turn of the head.
for frame,amount in [(1,0),(25,1),(49,0),(73,-.7),(97,0)]:
 for name,axis,angle in [('Spine',0,.024),('Chest',2,.035),('Head',1,.10),('UpperArm.L',0,.085),('UpperArm.R',0,-.065),('Forearm.L',0,.14),('Forearm.R',0,.09)]:
  q=rig.pose.bones[name];q.rotation_mode='XYZ';q.rotation_euler[axis]=angle*amount;q.keyframe_insert(data_path='rotation_euler',frame=frame,group=name)
rig.animation_data.action.name='Демо · дыхание и поворот';b.context.scene.frame_end=97;b.context.scene.frame_set(1)
b.ops.mesh.primitive_cylinder_add(vertices=96,radius=2.45,depth=.19,location=(0,0,-.105));o=b.context.object;o.name='Подиум';o.data.materials.append(floor);md=o.modifiers.new('Кромка','BEVEL');md.width=.075;md.segments=5
b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.21));b.context.object.data.materials.append(floor)
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def light(n,p,target,c,e,size):
 l=b.data.lights.new(n,'AREA');l.energy=e;l.color=c;l.shape='DISK';l.size=size;o=b.data.objects.new(n,l);b.context.collection.objects.link(o);o.location=p;aim(o,target)
light('Мягкий тёплый свет',(-4,-6,8),(0,0,3.6),(1,.79,.63),950,5);light('Голубой заполняющий',(4,-3,6),(0,0,3),(.48,.70,1),760,4);light('Огненный контровой',(2,4,7),(0,0,3.5),(1,.30,.10),1250,3)
b.ops.object.camera_add(location=(6,-13,5.0));cam=b.context.object;aim(cam,(0,0,3.08));cam.data.type='ORTHO';cam.data.ortho_scale=7.15
sc=b.context.scene;sc.camera=cam;sc.world=b.data.worlds.new('Студия');sc.world.color=(.17,.17,.17);sc.render.engine='CYCLES';sc.cycles.samples=20;sc.cycles.use_denoising=True;sc.render.threads_mode='FIXED';sc.render.threads=4;sc.render.resolution_x=760;sc.render.resolution_y=880;sc.render.resolution_percentage=100
b.ops.object.select_all(action='DESELECT');b.context.view_layer.objects.active=rig;rig.select_set(True)
for a in b.context.screen.areas:
 if a.type=='VIEW_3D':a.spaces.active.region_3d.view_distance=10;a.spaces.active.region_3d.view_location=(0,0,3);a.spaces.active.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
b.ops.wm.save_as_mainfile(filepath=f'/home/user/character/{suitname}.blend');sc.render.filepath=f'/home/user/character/{suitname}.jpg';sc.render.image_settings.file_format='JPEG';b.ops.render.render(write_still=True)
