"""Shared bridge materials and placement. Importing this module never changes a level."""
import os
from pathlib import Path
import runpy
import unreal
ROOT=Path(unreal.Paths.project_dir()).resolve().parent
ASSET_ROOT=os.environ.get("AIGOLFER_GENERATED_ROOT","/Game/AIGolfer/Generated/Hole12")
actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets=unreal.AssetToolsHelpers.get_asset_tools()
mel=unreal.MaterialEditingLibrary
import_texture=runpy.run_path(str(Path(__file__).with_name("hole12_texture.py")))["import_texture"]

def bridge_material(deck=False):
    override=os.environ.get("AIGOLFER_BRIDGE_DECK_MATERIAL" if deck else "AIGOLFER_BRIDGE_MATERIAL")
    if override:
        mat=unreal.EditorAssetLibrary.load_asset(override)
        if not isinstance(mat,unreal.MaterialInterface):
            raise RuntimeError("Invalid bridge material override")
        return mat
    name="M_HoganTurf_V2" if deck else "M_HoganMasonry_V2"
    if unreal.EditorAssetLibrary.does_asset_exist(ASSET_ROOT+"/"+name):
        return unreal.EditorAssetLibrary.load_asset(ASSET_ROOT+"/"+name)
    mat=assets.create_asset(name,ASSET_ROOT,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Cannot create bridge material")
    folder=Path(os.environ.get("AIGOLFER_MATERIALS_DIR",str(ROOT/"data/materials")))
    def local(stem):
        return next((folder/(stem+ext) for ext in (".jpg",".png") if (folder/(stem+ext)).is_file()),None)
    def prop(obj,output,property):
        if not mel.connect_material_property(obj,output,property):
            raise RuntimeError("Bridge material connection failed")
    for suffix,kind,sampler,property,fallback in (
        ("diff","color",unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,unreal.MaterialProperty.MP_BASE_COLOR,(.10,.24,.045) if deck else (.36,.32,.26)),
        ("normal","normal",unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,unreal.MaterialProperty.MP_NORMAL,(0,0,1)),
        ("rough","mask",unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,unreal.MaterialProperty.MP_ROUGHNESS,.86)):
        file=local(("grass_" if deck else "stone_")+suffix)
        if file:
            tex=import_texture(file,("T_BridgeGrass_" if deck else "T_Stone_")+suffix,kind)
            obj=mel.create_material_expression(mat,unreal.MaterialExpressionTextureSample)
            obj.set_editor_property("texture",tex)
            obj.set_editor_property("sampler_type",sampler)
            prop(obj,"R" if kind=="mask" else "",property)
        elif isinstance(fallback,tuple):
            obj=mel.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector)
            obj.set_editor_property("constant",unreal.LinearColor(*fallback,1))
            prop(obj,"",property)
        else:
            obj=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
            obj.set_editor_property("r",fallback)
            prop(obj,"",property)
    if not deck and not local("stone_diff"):
        unreal.log_warning("Bridge masonry is untextured; fetch_materials.py --stone or supply a stone material")
    mel.recompile_material(mat)
    return mat


def place_bridge(landscape,data,label="AI Golfer - Hogan Bridge",materials=None,
                 display_only=False):
    if any(a.get_actor_label()==label for a in actors.get_all_level_actors()):
        raise RuntimeError(label+" already exists; refusing duplicate placement")
    center,extent=landscape.get_actor_bounds(False)
    origin_z=landscape.get_actor_location().z
    x,y,z=data["center_cm"]
    if data.get("schema_version")!=1 or not data.get("source") or not data.get("stone_index_count"):
        raise RuntimeError("Invalid bridge geometry or missing provenance")
    material,deck=materials if materials is not None else (bridge_material(),bridge_material(deck=True))
    actor=actors.spawn_actor_from_class(unreal.GolfBridge,
        unreal.Vector(center.x+x,center.y+y,origin_z+z),
        unreal.Rotator(roll=0,pitch=0,yaw=data["yaw_deg"]))
    if not actor:
        raise RuntimeError("Bridge actor spawn failed")
    actor.set_actor_label(label)
    try:
        ok=actor.build_bridge([unreal.Vector(*v) for v in data["vertices_cm"]],
        data["triangles"],[unreal.Vector(*v) for v in data["normals"]],
        [unreal.Vector2D(*v) for v in data["uv"]],material,int(data["stone_index_count"]),deck)
        if not ok:
            raise RuntimeError("Invalid exported bridge mesh")
    except Exception:
        actors.destroy_actor(actor)
        raise
    if display_only:
        actor.set_actor_enable_collision(False)
    unreal.log(label+" placed; visual verification pending")
    return actor

