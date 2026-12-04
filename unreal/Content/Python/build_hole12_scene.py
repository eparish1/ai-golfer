"""Run inside UE 5.7 editor in a new empty non-partitioned level.

Builds a centered native Landscape, generates a material from the course map,
optionally binds local PBR textures, and instances user-imported tree meshes.
No saves of the level, no deletion of existing actors, no external downloads.
"""
import json
import os
from pathlib import Path
import runpy
import unreal

ROOT = Path(unreal.Paths.project_dir()).resolve().parent
MANIFEST = Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",
    str(ROOT / "data/unreal/hole12/landscape.json"))).resolve()
DATA = MANIFEST.parent
m = json.loads(MANIFEST.read_text())
ASSET_ROOT = "/Game/AIGolfer/Generated/Hole12"
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary

if any(isinstance(a, unreal.LandscapeProxy) for a in actors.get_all_level_actors()):
    raise RuntimeError("Use a new empty level; existing landscapes are not overwritten")
if any(isinstance(a, unreal.PlayerStart) for a in actors.get_all_level_actors()):
    raise RuntimeError("Remove existing PlayerStart before building")
if not hasattr(unreal, "GolfLandscapeLibrary"):
    raise RuntimeError("Rebuild the AIGolferEditor C++ target first")


def import_texture(path, name, kind="color", clamp=False):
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
    elif kind == "mask":
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
    if clamp:
        texture.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP)
        texture.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    texture.set_editor_property("virtual_texture_streaming", False)
    return texture


def material():
    name = "M_GolfGround"
    target = ASSET_ROOT + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(target):
        # Never overwrite artist-edited material.
        unreal.log_warning("Reusing existing generated material; delete manually to regenerate")
        return unreal.EditorAssetLibrary.load_asset(target)
    mat = assets.create_asset(name, ASSET_ROOT, unreal.Material, unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Material creation failed")
    index = 0
    def node(cls, **props):
        nonlocal index
        obj = mel.create_material_expression(mat, cls, -1500 + (index//8)*280, (index%8)*180)
        index += 1
        for key,val in props.items():
            obj.set_editor_property(key,val)
        return obj
    def link(a,b,pin,output=""):
        if not mel.connect_material_expressions(a,output,b,pin):
            raise RuntimeError("Material expression connection failed: " + pin)
    def const(x):
        return node(unreal.MaterialExpressionConstant, r=x)
    def vec2(x,y):
        return node(unreal.MaterialExpressionConstant2Vector,r=x,g=y)
    def op(cls,a,b):
        obj=node(cls)
        link(a,obj,"A")
        link(b,obj,"B")
        return obj
    def sample(tex,uv,kind):
        sampler={"color":unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
                 "mask":unreal.MaterialSamplerType.SAMPLERTYPE_MASKS,
                 "normal":unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL}[kind]
        obj=node(unreal.MaterialExpressionTextureSample, texture=tex, sampler_type=sampler)
        link(uv,obj,"UVs")
        return obj
    def assign(obj,prop,output=""):
        if not mel.connect_material_property(obj,output,prop):
            raise RuntimeError("Material property connection failed")
    world=node(unreal.MaterialExpressionWorldPosition)
    xy=node(unreal.MaterialExpressionComponentMask,r=True,g=True,b=False,a=False)
    link(world,xy,"Input")
    width,depth=m["surface_extent_cm"]
    uv=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionDivide,xy,vec2(width,depth)),vec2(.5,.5))
    palette=sample(import_texture(DATA/m["surface_texture"],"T_Surface",clamp=True),uv,"color")
    base=palette
    # Optional photographic materials, already downloaded or provided locally.
    materials=Path(os.environ.get("AIGOLFER_MATERIALS_DIR",str(ROOT/"data/materials")))
    def local(stem):
        return next((materials/(stem+ext) for ext in (".jpg",".png") if (materials/(stem+ext)).is_file()),None)
    # Use physically based grass detail as a starting point; mapped colors are
    # maintained, and sand/woodland-specific PBR blending is a subsequent pass.
    grass=local("grass_diff")
    detail_uv=op(unreal.MaterialExpressionDivide,xy,const(180.0))
    if grass:
        photo=sample(import_texture(grass,"T_GrassColor"),detail_uv,"color")
        dot=node(unreal.MaterialExpressionDotProduct)
        weights=node(unreal.MaterialExpressionConstant3Vector,constant=unreal.LinearColor(.2126,.7152,.0722,1))
        link(photo,dot,"A","RGB")
        link(weights,dot,"B")
        factor=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionMultiply,dot,const(2.0)),const(.65))
        base=op(unreal.MaterialExpressionMultiply,palette,factor)
    assign(base,unreal.MaterialProperty.MP_BASE_COLOR,"RGB" if base==palette else "")
    assign(const(.87),unreal.MaterialProperty.MP_ROUGHNESS)
    # Normal/rough maps are deliberately not applied everywhere: the mask-based
    # PBR material will separate grass, bunker, woodland and creek bed.
    mel.recompile_material(mat)
    return mat


mat = material()
landscape = unreal.GolfLandscapeLibrary.import_heightfield(
    str(DATA/m["heightmap_raw"]), int(m["size"]), unreal.Vector(*m["scale"]), mat)
if not landscape:
    raise RuntimeError("Native landscape creation failed; check editor log")
actors.set_selected_level_actors([landscape])
os.environ["AIGOLFER_LANDSCAPE_MANIFEST"] = str(MANIFEST)
runpy.run_path(str(Path(__file__).with_name("setup_hole12.py")),run_name="__main__")

tree_asset = os.environ.get("AIGOLFER_TREE_MESH")
if tree_asset:
    mesh = unreal.EditorAssetLibrary.load_asset(tree_asset)
    if not isinstance(mesh,unreal.StaticMesh):
        raise RuntimeError("AIGOLFER_TREE_MESH must identify an imported Static Mesh")
    records = json.loads((DATA/m["trees"]).read_text())
    locations = [unreal.Vector(*t["location_cm"]) for t in records]
    heights = [float(t["height_cm"]) for t in records]
    if records and not unreal.GolfLandscapeLibrary.place_trees(mesh,locations,heights,"AI Golfer - Trees",65000.0):
        raise RuntimeError("Tree placement failed")
else:
    unreal.log_warning("No tree model supplied: import a licensed tree mesh and use place_hole12_trees.py")
unreal.log("Scene built. Inspect terrain alignment and save the level and generated content manually.")
