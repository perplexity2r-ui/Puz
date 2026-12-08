import bpy, math, random
from mathutils import Vector
b=bpy;b.ops.wm.read_factory_settings(use_empty=True)
def mat(n,c,r=.4,m=0):
 a=b.data.materials.new(n);a.diffuse_color=(*c,1);a.use_nodes=True;p=a.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=r;p.inputs['Metallic'].default_value=m;return a
skin=mat('Тёплая кожа',(.66,.29,.15),.46);blue=mat('Кобальтовый костюм',(.015,.048,.26),.24,.27);dark=mat('Тёмно-синие вставки',(.009,.015,.045),.32,.15);gold=mat('Золотая отделка',(.83,.43,.07),.25,.63);hair=mat('Чёрные волосы',(.024,.013,.009),.34);lip=mat('Губы',(.35,.105,.063));mouth=mat('Тень рта',(.053,.014,.011));white=mat('Слоновая кость',(.9,.79,.62));iris=mat('Радужка',(.12,.055,.023));floor=mat('Графит',(.036,.044,.063),.58)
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
join('Костюм · торс',[ell('Живот',(0,-.18,3.68),(1.37,1.03,1.1),blue),ell('Грудная клетка',(0,.02,4.46),(1.28,.77,.9),blue),ell('Таз',(0,.09,2.87),(.98,.67,.57),blue),*[ell('Грудь',(s*.56,-.42,4.62),(.69,.48,.47),blue) for s in [-1,1]]]);ell('Плавки',(0,.015,2.81),(1.03,.72,.49),dark);ell('Золотая пряжка',(0,-.697,3.02),(.29,.085,.104),gold)
for s in [-1,1]:
 join('Рука '+str(s),[ell('Дельта',(s*1.21,-.005,4.72),(.54,.52,.56),skin),limb('Плечо',(s*1.38,.02,4.56),(s*1.72,.025,3.98),.39,.43,skin),limb('Предплечье',(s*1.71,.015,4.04),(s*1.85,-.23,3.29),.32,.35,skin),ell('Кулак',(s*1.87,-.28,3.18),(.29,.29,.34),skin),ell('Большой палец',(s*1.69,-.47,3.25),(.13,.15,.20),skin)],.027)
 for i in range(3):
  z=3.04+i*.104;curve('Сгиб пальца',[(s*1.77,-.54,z),(s*1.92,-.563,z-.018),(s*2.02,-.50,z+.014)],.012,lip)
 join('Нога '+str(s),[limb('Бедро',(s*.69,.04,2.67),(s*.82,-.13,1.68),.61,.62,skin),ell('Колено',(s*.82,-.15,1.55),(.39,.43,.39),skin),limb('Голень',(s*.82,-.055,1.49),(s*.88,.05,.44),.38,.41,skin)],.035)
 join('Сапог '+str(s),[ell('Голенище',(s*.88,.035,.55),(.35,.39,.48),dark),ell('Ступня',(s*.90,-.21,.245),(.39,.65,.24),dark)],.03)
 curve('Золотая лямка',[(s*.79,-.51,4.94),(s*.88,-.32,5.19),(s*.97,-.04,5.26),(s*.97,.29,5.12),(s*.87,.52,4.98)],.084,gold)
join('Голова и шея',[ell('Шея',(0,0,5.18),(.56,.5,.44),skin),ell('Череп',(0,-.02,5.64),(.438,.403,.50),skin),ell('Челюсть',(0,-.22,5.45),(.377,.307,.274),skin),ell('Подбородок',(0,-.27,5.34),(.28,.24,.18),skin),ell('Нос',(0,-.455,5.64),(.112,.151,.135),skin),*[ell('Щека',(s*.219,-.335,5.55),(.16,.16,.16),skin) for s in [-1,1]],*[ell('Ухо',(s*.418,-.015,5.58),(.092,.104,.157),skin) for s in [-1,1]]],.016)
for s in [-1,1]:
 ell('Веко',(s*.168,-.394,5.718),(.135,.079,.066),lip);ell('Глаз',(s*.168,-.447,5.718),(.103,.035,.037),white);ell('Радужка',(s*.148,-.475,5.716),(.031,.013,.032),iris);ell('Зрачок',(s*.148,-.483,5.716),(.015,.008,.018),hair)
 curve('Тяжёлая бровь',[(s*.06,-.454,5.767),(s*.17,-.438,5.808),(s*.28,-.372,5.797)],.035,hair)
 ell('Ноздря',(s*.065,-.562,5.587),(.028,.02,.018),lip)
curve('Ухмылка',[(-.245,-.43,5.511),(-.12,-.504,5.454),(.04,-.526,5.444),(.19,-.469,5.481),(.24,-.434,5.525)],.031,mouth)
curve('Видимые зубы',[(-.156,-.503,5.477),(-.025,-.544,5.458),(.112,-.513,5.474),(.175,-.48,5.496)],.012,white)
ell('Основа причёски',(0,.04,5.923),(.438,.386,.233),hair);random.seed(17)
for i in range(12):
 x=(i-5.5)*.063;z=6.085+.045*math.cos(x*6);curve('Зачёсанная прядь',[(x,.25,z-.065),(x-.05,.03,z+.04),(x-.081,-.20,z-.015),(x+.012,-.347,5.88+.12*abs(x))],.052+random.random()*.02,hair)
curve('Локон',[(-.22,-.32,6.016),(-.30,-.391,5.927),(-.221,-.417,5.859),(-.171,-.42,5.914)],.046,hair)
# Keep just the character selected for easy export from Blender.
model=list(b.context.scene.objects);col=b.data.collections.new('ПЕРСОНАЖ');b.context.scene.collection.children.link(col)
for o in model:
 for c in list(o.users_collection):c.objects.unlink(o)
 col.objects.link(o)
b.ops.mesh.primitive_cylinder_add(vertices=96,radius=2.45,depth=.19,location=(0,0,-.105));o=b.context.object;o.name='Подиум';o.data.materials.append(floor);md=o.modifiers.new('Кромка','BEVEL');md.width=.075;md.segments=5
b.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.21));b.context.object.data.materials.append(floor)
def aim(o,p):o.rotation_euler=(Vector(p)-o.location).to_track_quat('-Z','Y').to_euler()
def light(n,p,target,c,e,size):
 l=b.data.lights.new(n,'AREA');l.energy=e;l.color=c;l.shape='DISK';l.size=size;o=b.data.objects.new(n,l);b.context.collection.objects.link(o);o.location=p;aim(o,target)
light('Мягкий тёплый свет',(-4,-6,8),(0,0,3.6),(1,.79,.63),950,5);light('Голубой заполняющий',(4,-3,6),(0,0,3),(.48,.70,1),760,4);light('Огненный контровой',(2,4,7),(0,0,3.5),(1,.30,.10),1250,3)
b.ops.object.camera_add(location=(6,-13,5.0));cam=b.context.object;aim(cam,(0,0,3.08));cam.data.type='ORTHO';cam.data.ortho_scale=7.15
sc=b.context.scene;sc.camera=cam;sc.world=b.data.worlds.new('Студия');sc.world.color=(.17,.17,.17);sc.render.engine='CYCLES';sc.cycles.samples=20;sc.cycles.use_denoising=True;sc.render.threads_mode='FIXED';sc.render.threads=4;sc.render.resolution_x=760;sc.render.resolution_y=880;sc.render.resolution_percentage=100
b.ops.object.select_all(action='DESELECT');b.context.view_layer.objects.active=model[0]
for a in b.context.screen.areas:
 if a.type=='VIEW_3D':a.spaces.active.region_3d.view_distance=10;a.spaces.active.region_3d.view_location=(0,0,3);a.spaces.active.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
b.ops.wm.save_as_mainfile(filepath='/home/user/character/Comic-Brute.blend');sc.render.filepath='/home/user/character/Comic-Brute.jpg';sc.render.image_settings.file_format='JPEG';b.ops.render.render(write_still=True)
