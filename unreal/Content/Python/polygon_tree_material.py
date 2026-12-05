"""Opaque vertex-color material for solid polygon tree proxies."""
import unreal

def material():
    folder="/Game/AIGolfer/Vegetation/Generated"
    name="M_PolygonTree_V1"
    path=folder+"/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    mel=unreal.MaterialEditingLibrary
    mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Polygon tree material creation failed")
    mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_OPAQUE)
    vertex=mel.create_material_expression(mat,unreal.MaterialExpressionVertexColor)
    rough=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
    rough.set_editor_property("r",.92)
    if not mel.connect_material_property(vertex,"",unreal.MaterialProperty.MP_BASE_COLOR):
        raise RuntimeError("Polygon vertex colors connection failed")
    if not mel.connect_material_property(rough,"",unreal.MaterialProperty.MP_ROUGHNESS):
        raise RuntimeError("Polygon roughness connection failed")
    mel.set_material_usage(mat,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    mel.recompile_material(mat)
    return mat
