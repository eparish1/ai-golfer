"""Shared local texture import for generated Hole12 materials."""
import hashlib
import os
import unreal
ASSET_ROOT = os.environ.get("AIGOLFER_GENERATED_ROOT", "/Game/AIGolfer/Generated/Hole12")
assets=unreal.AssetToolsHelpers.get_asset_tools()

def import_texture(path, name, kind="color", clamp=False):
    if not path.is_file():
        raise RuntimeError("Missing texture "+str(path))
    digest=hashlib.sha256(path.read_bytes()+f"{kind}:{clamp}".encode()).hexdigest()[:12]
    name=name+"_"+digest
    target = ASSET_ROOT + "/" + name
    existing = unreal.EditorAssetLibrary.load_asset(target) if unreal.EditorAssetLibrary.does_asset_exist(target) else None
    if existing:
        return existing
    if not path.is_file():
        raise RuntimeError("Missing texture " + str(path))
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", str(path))
    task.set_editor_property("destination_path", ASSET_ROOT)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", False)
    task.set_editor_property("save", False)
    assets.import_asset_tasks([task])
    imported = task.get_objects()
    texture = next((x for x in imported if isinstance(x, unreal.Texture2D)), None)
    if not texture:
        raise RuntimeError("Failed texture import " + str(path))
    texture.set_editor_property("srgb", kind == "color")
    if kind == "normal":
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        # Source nor_gl maps have OpenGL Y convention.
        texture.set_editor_property("flip_green_channel", True)
    elif kind == "distance":
        # Avoid BC block compression artifacts on the signed-distance zero crossing.
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_VECTOR_DISPLACEMENTMAP)
        texture.set_editor_property("max_texture_size",8192)
        texture.set_editor_property("lod_bias",0)
    elif kind == "mask":
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    if clamp:
        texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property("virtual_texture_streaming", False)
    return texture

