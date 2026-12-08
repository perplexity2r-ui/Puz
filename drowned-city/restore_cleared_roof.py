import bpy,sys,os
from mathutils import Vector
from breaches import cut_geometry
p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'Drowned-City.blend');bpy.ops.wm.open_mainfile(filepath=p);s=bpy.context.scene
hotel='Разбитая гостиница';frame=next(o for o in s.objects if o.name.startswith(hotel+' / 01 /')).matrix_world.copy()
for o in list(s.objects):
 if o.name.startswith((hotel+' / подрезка у парапета',hotel+' / подрезанный бетон')):bpy.data.objects.remove(o,do_unlink=True)
def combine(name,sources,mat):
 v=[];f=[]
 for mesh,accept in sources:
  ids={}
  for poly in mesh.polygons:
   if not accept(poly):continue
   face=[]
   for i in poly.vertices:
    if i not in ids:ids[i]=len(v);v.append(mesh.vertices[i].co.copy())
    face.append(ids[i])
   f.append(face)
 q=bpy.data.meshes.new(name);q.from_pydata(v,[],f);q.materials.append(mat);q.update();return q
for suffix in ('серый','слоновая кость'):
 tag=hotel+' / Бетон / '+suffix;o=bpy.data.objects[tag];original=bpy.data.meshes[tag];edited=o.data
 def isroof(mesh,p):return min(mesh.vertices[i].co.z for i in p.vertices)>=30.99
 roof=combine(tag+' / исходные обломки',[(original,lambda p:isroof(original,p))],original.materials[0]);o.data=roof
 for box in [(-.067,.153,.117,.542,10.068,11.3),(-.086,.18,-.34,.48,10.057,11.55),(-.16,.21,-.38,-.15,10.057,11.55)]:
  x,X,y,Y,z,Z=box;planes=[(Vector((1,0,0)),X),(Vector((-1,0,0)),-x),(Vector((0,1,0)),Y),(Vector((0,-1,0)),-y),(Vector((0,0,1)),Z),(Vector((0,0,-1)),-z)];cut_geometry(o,frame.inverted()@o.matrix_world,planes,box)
 restored=o.data;o.data=combine(tag+' / крыша после расчистки',[(edited,lambda p:not isroof(edited,p)),(restored,lambda p:True)],original.materials[0]);print(suffix,len(o.data.polygons))
bpy.context.preferences.filepaths.save_version=0;bpy.ops.wm.save_as_mainfile(filepath=p,compress=True)
