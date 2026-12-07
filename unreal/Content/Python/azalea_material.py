"""Two-sided vertex-colored foliage for original azalea meshes."""
import unreal

def material(revision="bloom_v1"):
    folder="/Game/AIGolfer/Vegetation/Generated"
    name={"bloom_v1":"M_Azalea_Bloom_V1","bloom_v2":"M_Azalea_Bloom_V2",
          "camellia_v1":"M_Camellia_V1","hole_botany_v1":"M_BackNine_Botany_V1",
          "augusta_garden_v1":"M_Augusta_Garden_V1"}[revision]
    path=folder+"/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        return unreal.EditorAssetLibrary.load_asset(path)
    mel=unreal.MaterialEditingLibrary
    mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset(name,folder,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Azalea material creation failed")
    mat.set_editor_property("two_sided",True)
    mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_OPAQUE)
    mat.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    vertex=mel.create_material_expression(mat,unreal.MaterialExpressionVertexColor)
    rough=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
    rough.set_editor_property("r",.82 if revision=="augusta_garden_v1" else .61 if revision=="hole_botany_v1" else .58 if revision=="camellia_v1" else .87 if revision=="bloom_v2" else .78)
    mul=mel.create_material_expression(mat,unreal.MaterialExpressionMultiply)
    mul.set_editor_property("const_b",.27 if revision=="augusta_garden_v1" else .34 if revision!="bloom_v1" else .55)
    if not mel.connect_material_expressions(vertex,"",mul,"A"):
        raise RuntimeError("Azalea subsurface connection failed")
    for node,prop in ((vertex,unreal.MaterialProperty.MP_BASE_COLOR),
                      (rough,unreal.MaterialProperty.MP_ROUGHNESS),
                      (mul,unreal.MaterialProperty.MP_SUBSURFACE_COLOR)):
        if not mel.connect_material_property(node,"",prop):
            raise RuntimeError("Azalea material connection failed")
    mel.set_material_usage(mat,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    mel.recompile_material(mat)
    return mat
