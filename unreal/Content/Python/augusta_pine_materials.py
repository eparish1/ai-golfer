"""Two cheap, shared texture materials for the close/mid pine geometry."""
import os
from pathlib import Path
import runpy
import unreal

FOLDER="/Game/AIGolfer/Vegetation/AugustaPineV2"
HERE=Path(__file__).parent

def make(name, texture_path, masked, preserve_alpha=False):
    library=unreal.EditorAssetLibrary
    folder=FOLDER+"Coverage" if masked and preserve_alpha else FOLDER
    path=folder+"/"+name
    if library.does_asset_exist(path):
        return library.load_asset(path)
    key="AIGOLFER_GENERATED_ROOT"
    previous=os.environ.get(key)
    try:
        os.environ[key]=folder
        tex=runpy.run_path(str(HERE/"hole12_texture.py"))["import_texture"](
            texture_path,"T_"+name,clamp=masked)
    finally:
        if previous is None: os.environ.pop(key,None)
        else: os.environ[key]=previous
    mat=unreal.AssetToolsHelpers.get_asset_tools().create_asset(
        name,folder,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Cannot create pine material "+name)
    mel=unreal.MaterialEditingLibrary
    try:
        mat.set_editor_property("dithered_lod_transition",True)
        if masked:
            mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_MASKED)
            mat.set_editor_property("two_sided",True)
            mat.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
            mat.set_editor_property("opacity_mask_clip_value",.29)
            if preserve_alpha:
                # Match the material's cutout threshold in generated mipmaps:
                # narrow sprays should not vanish just because they are distant.
                tex.set_editor_property("alpha_coverage_thresholds",unreal.Vector4(0.,0.,0.,.29))
                tex.set_editor_property("do_scale_mips_for_alpha_coverage",True)
        sample=mel.create_material_expression(mat,unreal.MaterialExpressionTextureSample)
        sample.set_editor_property("texture",tex)
        sample.set_editor_property("sampler_type",unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
        shade=mel.create_material_expression(mat,unreal.MaterialExpressionVertexColor)
        product=mel.create_material_expression(mat,unreal.MaterialExpressionMultiply)
        rough=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
        rough.set_editor_property("r",.94)
        def link(source,socket,target,value):
            if not mel.connect_material_expressions(source,socket,target,value):
                raise RuntimeError("Cannot wire pine shader "+value)
        def bind(node,socket,prop):
            if not mel.connect_material_property(node,socket,prop):
                raise RuntimeError("Cannot assign pine shader property "+str(prop))
        link(sample,"",product,"A")
        link(shade,"",product,"B")
        bind(product,"",unreal.MaterialProperty.MP_BASE_COLOR)
        bind(rough,"",unreal.MaterialProperty.MP_ROUGHNESS)
        if masked:
            bind(sample,"A",unreal.MaterialProperty.MP_OPACITY_MASK)
            bind(product,"",unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
        mel.set_material_usage(mat,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        mel.recompile_material(mat)
        for asset in (tex,mat):
            if not library.save_loaded_asset(asset,only_if_is_dirty=True):
                raise RuntimeError("Cannot save pine shader package "+asset.get_path_name())
    except Exception:
        library.delete_asset(path)
        raise
    return mat

def apply(mesh,source_root,preserve_alpha=False):
    expected={"bark":("M_AugustaBark", "bark.jpg",False),
              "canopy":("M_AugustaNeedles","pine.png",True)}
    found=set()
    for idx,slot in enumerate(mesh.get_editor_property("static_materials")):
        materials=slot.get_editor_property("material_interface")
        label=" ".join((str(slot.get_editor_property("material_slot_name")),
            str(slot.get_editor_property("imported_material_slot_name")),materials.get_name() if materials else "")).lower()
        for role,(name,texture,masked) in expected.items():
            if role in label or name.lower() in label:
                if role in found:
                    raise RuntimeError("Duplicate pine shader slot "+role)
                mesh.set_material(idx,make(name,Path(source_root)/"textures"/texture,masked,preserve_alpha))
                found.add(role)
                break
    if found!=set(expected):
        raise RuntimeError("Missing pine bark or canopy shader slot")
