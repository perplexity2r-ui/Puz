"""Create a static, unrigged Shiota copy beside the animation FBX examples.

Run in Blender 4.5+ with:
  blender --background --python tools/create_shiota_static_copy.py --
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "assets" / "Shiota.glb"
EXAMPLE_DIR = ROOT / "примеры анимации"
DEFAULT_BLEND = EXAMPLE_DIR / "Shiota-NoBones.blend"
DEFAULT_GLB = EXAMPLE_DIR / "Shiota-NoBones.glb"
DEFAULT_FBX = EXAMPLE_DIR / "Shiota-NoBones.fbx"


def cli_args():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--blend", type=Path, default=DEFAULT_BLEND)
    parser.add_argument("--glb", type=Path, default=DEFAULT_GLB)
    parser.add_argument("--fbx", type=Path, default=DEFAULT_FBX)
    return parser.parse_args(values)


def prepare_fbx_materials(objects):
    prepared = set()
    image_paths = {}
    for obj in objects:
        for material in obj.data.materials:
            if material is None or material in prepared:
                continue
            prepared.add(material)
            image = next(
                (node.image for node in material.node_tree.nodes
                 if node.type == "TEX_IMAGE" and node.image is not None),
                None,
            ) if material.use_nodes and material.node_tree else None
            if image is None:
                continue
            if image not in image_paths:
                if image.packed_file is None:
                    image.pack()
                image_path = Path(tempfile.gettempdir()) / "shiota-fbx-textures" / f"{len(image_paths):02d}-{image.name}.png"
                image_path.parent.mkdir(parents=True, exist_ok=True)
                image.filepath_raw = str(image_path)
                image.file_format = "PNG"
                image.save()
                image.filepath = str(image_path)
                image_paths[image] = image_path

            material.use_nodes = True
            nodes = material.node_tree.nodes
            links = material.node_tree.links
            nodes.clear()
            output = nodes.new("ShaderNodeOutputMaterial")
            shader = nodes.new("ShaderNodeBsdfPrincipled")
            shader.inputs["Roughness"].default_value = 0.88
            texcoord = nodes.new("ShaderNodeTexCoord")
            texture = nodes.new("ShaderNodeTexImage")
            texture.image = image
            links.new(texcoord.outputs["UV"], texture.inputs["Vector"])
            links.new(texture.outputs["Color"], shader.inputs["Base Color"])
            links.new(texture.outputs["Alpha"], shader.inputs["Alpha"])
            links.new(shader.outputs["BSDF"], output.inputs["Surface"])
            material.diffuse_color = (1.0, 1.0, 1.0, 1.0)
            if hasattr(material, "surface_render_method"):
                material.surface_render_method = "DITHERED"


def main():
    args = cli_args()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.import_scene.gltf(filepath=str(args.model.resolve()))
    scene = bpy.context.scene
    scene.frame_set(0)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    source_meshes = [
        obj for obj in scene.objects
        if obj.type == "MESH" and any(modifier.type == "ARMATURE" for modifier in obj.modifiers)
    ]
    if not source_meshes:
        raise RuntimeError("No skinned Shiota mesh objects were found")

    collection = bpy.data.collections.new("Shiota - static mesh copy (no rig)")
    scene.collection.children.link(collection)
    static_objects = []
    for source in source_meshes:
        evaluated = source.evaluated_get(depsgraph)
        mesh = bpy.data.meshes.new_from_object(
            evaluated,
            preserve_all_data_layers=True,
            depsgraph=depsgraph,
        )
        mesh.name = f"{source.name} - no bones"
        obj = bpy.data.objects.new(f"{source.name} - no bones", mesh)
        collection.objects.link(obj)
        obj.matrix_world = evaluated.matrix_world.copy()
        for group in list(obj.vertex_groups):
            obj.vertex_groups.remove(group)
        static_objects.append(obj)

    # Remove the imported rig and source skinned meshes only after their evaluated
    # geometry has been copied into independent static meshes.
    for obj in list(scene.objects):
        if obj not in static_objects:
            bpy.data.objects.remove(obj, do_unlink=True)

    scene["sourceModel"] = str(args.model)
    scene["rigStatus"] = "Static geometry; armature deformation baked at frame 0; no bones or skin weights"
    for image in bpy.data.images:
        if image.source == "FILE" and image.packed_file is None:
            try:
                image.pack()
            except RuntimeError:
                pass

    if len([obj for obj in scene.objects if obj.type == "ARMATURE"]) != 0:
        raise RuntimeError("Armature removal failed")
    if any(len(obj.vertex_groups) > 0 or len(obj.modifiers) > 0 for obj in static_objects):
        raise RuntimeError("A copied mesh still contains bone weights or modifiers")

    args.blend.parent.mkdir(parents=True, exist_ok=True)
    args.glb.parent.mkdir(parents=True, exist_ok=True)
    args.fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in static_objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = next(
        (obj for obj in static_objects if obj.name.startswith("Body")), static_objects[0]
    )
    bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()))
    bpy.ops.export_scene.gltf(
        filepath=str(args.glb.resolve()),
        export_format="GLB",
        export_skins=False,
        export_animations=False,
        export_cameras=False,
        export_lights=False,
    )
    prepare_fbx_materials(static_objects)
    bpy.ops.export_scene.fbx(
        filepath=str(args.fbx.resolve()),
        use_selection=True,
        object_types={"MESH"},
        apply_unit_scale=True,
        add_leaf_bones=False,
        bake_anim=False,
        path_mode="COPY",
        embed_textures=True,
    )
    print(f"Created static copy from {len(source_meshes)} character meshes")
    print(f"Saved Blender file: {args.blend}")
    print(f"Exported unrigged GLB: {args.glb}")
    print(f"Exported unrigged FBX: {args.fbx}")


if __name__ == "__main__":
    main()
