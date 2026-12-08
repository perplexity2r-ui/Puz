import bpy
bpy.ops.wm.open_mainfile(filepath='/home/user/character/Anime-Brute-Red.blend')
bpy.ops.object.select_all(action='DESELECT')
for o in bpy.data.collections['ПЕРСОНАЖ'].objects:o.select_set(True)
rig=bpy.data.objects['RIG · анимация'];rig.animation_data_clear()
bpy.ops.export_scene.gltf(filepath='/home/user/assets/brute-red.glb',use_selection=True,export_animations=False)
