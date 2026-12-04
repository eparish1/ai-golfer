"""Apply only to project-generated turf. Licensed foliage materials remain untouched."""
import os
from pathlib import Path
import runpy
import unreal


def turf_material(role=None,blade_texture=None):
    assets=unreal.AssetToolsHelpers.get_asset_tools()
    mel=unreal.MaterialEditingLibrary
    folder="/Game/AIGolfer/Vegetation/Generated"
    benchmark=os.environ.get("AIGOLFER_BENCHMARK_TURF")=="1"
    textured=blade_texture is not None
    name="M_TexturedTurf_V1_"+role if textured else "M_OriginalTurf_V3" if benchmark else "M_OriginalTurf_V2"
    if unreal.EditorAssetLibrary.does_asset_exist(folder+"/"+name):
        return unreal.EditorAssetLibrary.load_asset(folder+"/"+name)
    mat=assets.create_asset(name,folder,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Failed to create generated turf material")
    mat.set_editor_property("two_sided",True)
    mat.set_editor_property("shading_model",unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    mat.set_editor_property("blend_mode",unreal.BlendMode.BLEND_OPAQUE)
    def node(cls,**props):
        n=mel.create_material_expression(mat,cls)
        for k,v in props.items():
            n.set_editor_property(k,v)
        return n
    def link(a,b,pin,out=""):
        if not mel.connect_material_expressions(a,out,b,pin):
            raise RuntimeError("Turf material expression connection failed: "+pin)
    def prop(a,pin,out=""):
        if not mel.connect_material_property(a,out,pin):
            raise RuntimeError(f"Turf material property connection failed: {pin} from {a.get_class().get_name()} output {out!r}")
    def const(v):
        return node(unreal.MaterialExpressionConstant,r=v)
    def vec(x,y,z):
        return node(unreal.MaterialExpressionConstant3Vector,constant=unreal.LinearColor(x,y,z,1))
    def op(cls,a,b,a_out="",b_out=""):
        c=node(cls)
        link(a,c,"A",a_out);link(b,c,"B",b_out)
        return c
    mul=unreal.MaterialExpressionMultiply
    add=unreal.MaterialExpressionAdd
    vc=node(unreal.MaterialExpressionVertexColor)
    # VertexColor has an unnamed primary RGB output in Unreal.
    base=vc
    if textured:
        importer=runpy.run_path(str(Path(__file__).with_name("hole12_texture.py")))["import_texture"]
        tex=importer(Path(blade_texture),"T_BladeVeins_V1",kind="mask",clamp=True)
        sample=node(unreal.MaterialExpressionTextureSample,texture=tex,sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
        base=op(mul,vc,sample)
        base=op(mul,base,const({"rough":1.05,"fairway":1.25,"fringe":1.15}[role]))
    prop(base,unreal.MaterialProperty.MP_BASE_COLOR)
    prop(op(mul,base,const(.65)),unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    prop(const({"rough":.86,"fairway":.79,"fringe":.82}[role] if textured else .86),unreal.MaterialProperty.MP_ROUGHNESS)
    world=node(unreal.MaterialExpressionWorldPosition)
    time=node(unreal.MaterialExpressionTime)
    phase=op(add,op(unreal.MaterialExpressionDotProduct,world,vec(.008,.005,0)),op(mul,time,const(.7)))
    wave=node(unreal.MaterialExpressionSine,period=1.0)
    link(phase,wave,"")
    weight=op(mul,vc,vc,"A","A")
    # alpha=0 at the blade root, 1 at its tip. Maximum motion about 1 cm.
    offset=op(mul,op(mul,wave,weight),vec(.85,.45,0))
    if textured:
        # Fade geometry into the ground before HISM culling, preserving the root.
        wind_scale={"rough":.65,"fairway":.15,"fringe":.25}[role]
        fade=node(unreal.MaterialExpressionPerInstanceFadeAmount)
        hide=op(unreal.MaterialExpressionSubtract,const(1.0),fade)
        lower=op(mul,op(mul,hide,vc,"","A"),vec(0,0,-{"rough":9.0,"fairway":2.2,"fringe":3.6}[role]))
        offset=op(add,op(mul,op(mul,offset,const(wind_scale)),fade),lower)
    prop(offset,unreal.MaterialProperty.MP_WORLD_POSITION_OFFSET)
    if benchmark:
        mel.set_material_usage(mat,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
    mel.recompile_material(mat)
    return mat
