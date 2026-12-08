import bpy, bmesh
from mathutils import Vector
bpy.ops.wm.open_mainfile(filepath='/home/user/character/Anime-Brute-Red.blend')
bpy.context.scene.frame_set(1)
bpy.ops.object.select_all(action='DESELECT')
for old in list(bpy.data.collections['ПЕРСОНАЖ'].objects):
 if not old.name.startswith(('Костюм · торс','Рука ','Сгиб пальца')):continue
 mesh=bpy.data.meshes.new_from_object(old.evaluated_get(bpy.context.evaluated_depsgraph_get()));mesh.transform(old.matrix_world)
 if old.name.startswith('Рука '):
  bm=bmesh.new();bm.from_mesh(mesh)
  bmesh.ops.bisect_plane(bm,geom=list(bm.verts)+list(bm.edges)+list(bm.faces),dist=.0001,plane_co=(0,0,3.91),plane_no=(0,0,1),clear_outer=True)
  bm.to_mesh(mesh);bm.free()
 n='Belly'  if old.name.startswith('Костюм') else 'ArmL' if sum(v.co.x for v in mesh.vertices)>0 else 'ArmR'
 anchor={'Belly':(0,-.2,4.1),'ArmL':(1.88,-.27,3.24),'ArmR':(-1.88,-.27,3.24)}[n]
 for v in mesh.vertices:v.co-=Vector(anchor)
 obj=bpy.data.objects.new(n,bpy.data.meshes.get(mesh.name));bpy.context.collection.objects.link(obj);obj.select_set(True)
bpy.ops.export_scene.gltf(filepath='/home/user/assets/first-person-brute.glb',use_selection=True,export_animations=False)
