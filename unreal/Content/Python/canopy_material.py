"""Explicit Unreal masked two-sided foliage, independent of glTF importer defaults."""
from pathlib import Path
import runpy
import unreal

def apply(mesh,role,source_root):
    folder=Path(__file__).parent
    root="/Game/AIGolfer/Generated/Hole12"
    name="M_Canopy_"+role+"_V2"
    dest=root+"/"+name
    mat=unreal.EditorAssetLibrary.load_asset(dest) if unreal.EditorAssetLibrary.does_asset_exist(dest) else None
    if not mat:
        tex_path=Path(source_root)/"textures"/("pine.png" if role=="pine" else "oak.png")
        tex=runpy.run_path(str(folder/"hole12_texture.py"))["import_texture"](tex_path,"T_Canopy_"+role)
        tools=unreal.AssetToolsHelpers.get_asset_tools()
        mat=tools.create_asset(name,root,unreal.Material,unreal.MaterialFactoryNew())
        if not mat:
            raise RuntimeError("Could not create explicit canopy material")
        mel=unreal.MaterialEditingLibrary
        try:
            mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_MASKED)
            mat.set_editor_property("two_sided",True)
            mat.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
            mat.set_editor_property("opacity_mask_clip_value",.30)
            sample=mel.create_material_expression(mat,unreal.MaterialExpressionTextureSample)
            sample.set_editor_property("texture",tex)
            sample.set_editor_property("sampler_type",unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
            def scalar(v):
                n=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
                n.set_editor_property("r",v)
                return n
            def prop(n,output,p):
                if not mel.connect_material_property(n,output,p):
                    raise RuntimeError("Canopy material connection failed: "+str(p))
            prop(sample,"",unreal.MaterialProperty.MP_BASE_COLOR)
            prop(sample,"A",unreal.MaterialProperty.MP_OPACITY_MASK)
            prop(sample,"",unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
            prop(scalar(.88),"",unreal.MaterialProperty.MP_ROUGHNESS)
            prop(scalar(.25),"",unreal.MaterialProperty.MP_SPECULAR)
            mel.recompile_material(mat)
        except Exception:
            unreal.EditorAssetLibrary.delete_asset(dest)
            raise
    slots=mesh.get_editor_property("static_materials")
    matches=[]
    for i,s in enumerate(slots):
        existing=s.get_editor_property("material_interface")
        labels=[str(s.get_editor_property("material_slot_name")),str(s.get_editor_property("imported_material_slot_name"))]
        if existing:
            labels.append(existing.get_name())
        if any("canopy" in label.lower() for label in labels):
            matches.append(i)
    if len(matches)!=1:
        raise RuntimeError(f"Expected one named Canopy slot on {mesh.get_name()}, got {matches}; inspect imported mesh")
    mesh.set_material(matches[0],mat)
    unreal.log(f"{role}: explicit masked, two-sided foliage applied to slot {matches[0]}")
