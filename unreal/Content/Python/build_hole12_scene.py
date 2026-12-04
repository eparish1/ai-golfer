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


def grass_type(label, mesh_key, density, cull_start, cull_end):
    """Create a reusable native grass asset from an artist-imported mesh."""
    mesh_path=os.environ.get(mesh_key)
    if os.environ.get("AIGOLFER_GENERATED_"+label.upper())=="1":
        density,cull_start,cull_end=(60.0,1500,2200) if label=="Rough" else (90.0,900,1500)
    if not mesh_path:
        return None
    mesh=unreal.EditorAssetLibrary.load_asset(mesh_path)
    if not isinstance(mesh,unreal.StaticMesh):
        raise RuntimeError(mesh_key+" must identify an imported Static Mesh")
    name="GT_"+label+("_OriginalV1" if os.environ.get("AIGOLFER_GENERATED_"+label.upper())=="1" else "")
    target=ASSET_ROOT+"/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(target):
        return unreal.EditorAssetLibrary.load_asset(target)
    gt=assets.create_asset(name,ASSET_ROOT,unreal.LandscapeGrassType,unreal.LandscapeGrassTypeFactory())
    if not gt:
        raise RuntimeError("Grass type creation failed: "+label)
    variety=unreal.GrassVariety(grass_mesh=mesh,
        grass_density=unreal.PerPlatformFloat(default=density),
        start_cull_distance=unreal.PerPlatformInt(default=cull_start),
        end_cull_distance=unreal.PerPlatformInt(default=cull_end),
        use_grid=True,placement_jitter=0.8,random_rotation=True,
        align_to_surface=True,cast_dynamic_shadow=False,
        affect_distance_field_lighting=False,
        scale_x=unreal.FloatInterval(0.85,1.15),
        scale_y=unreal.FloatInterval(0.85,1.15),
        scale_z=unreal.FloatInterval(0.85,1.15))
    gt.set_editor_property("grass_varieties",[variety])
    return gt


def material():
    name = "M_GolfGround_V3"
    target = ASSET_ROOT + "/" + name
    if unreal.EditorAssetLibrary.does_asset_exist(target):
        # Never overwrite artist-edited material.
        unreal.log_warning("Reusing existing generated material; delete manually to regenerate")
        return unreal.EditorAssetLibrary.load_asset(target)
    for required in ("mask_non_turf.png","mask_turf.png","mask_detail.png"):
        if required not in m.get("material_masks",{}) or not (DATA/required).is_file():
            raise RuntimeError("Regenerate landscape export with scripts/prepare-unreal-hole12.sh")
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
        link(a[0],obj,"A",a[1]) if isinstance(a,tuple) else link(a,obj,"A")
        link(b[0],obj,"B",b[1]) if isinstance(b,tuple) else link(b,obj,"B")
        return obj
    def lerp(a,b,weight):
        obj=node(unreal.MaterialExpressionLinearInterpolate)
        for pin,value in (("A",a),("B",b),("Alpha",weight)):
            link(value[0],obj,pin,value[1]) if isinstance(value,tuple) else link(value,obj,pin)
        return obj
    def vector(r,g,b):
        return node(unreal.MaterialExpressionConstant3Vector,constant=unreal.LinearColor(r,g,b,1))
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
    mask_files=m.get("material_masks",{})
    if "mask_non_turf.png" not in mask_files or "mask_turf.png" not in mask_files:
        raise RuntimeError("Regenerate landscape export with scripts/prepare-unreal-hole12.sh")
    non_turf=sample(import_texture(DATA/"mask_non_turf.png","T_NonTurfMasks",kind="mask",clamp=True),uv,"mask")
    turf=sample(import_texture(DATA/"mask_turf.png","T_TurfMasks",kind="mask",clamp=True),uv,"mask")
    sand,wood,water=(non_turf,"R"),(non_turf,"G"),(non_turf,"B")
    fairway,green,path=(turf,"R"),(turf,"G"),(turf,"B")
    detail=sample(import_texture(DATA/"mask_detail.png","T_DetailMasks",kind="mask",clamp=True),uv,"mask")
    wet,collar,lip=(detail,"R"),(detail,"G"),(detail,"B")
    # Source photos are optional but are blended only into their intended terrain class.
    materials=Path(os.environ.get("AIGOLFER_MATERIALS_DIR",str(ROOT/"data/materials")))
    def local(stem):
        return next((materials/(stem+ext) for ext in (".jpg",".png") if (materials/(stem+ext)).is_file()),None)
    def maps(label,tile,default_rough,default_color):
        detail_uv=op(unreal.MaterialExpressionDivide,xy,const(tile))
        color_path=local(label+"_diff")
        normal_path=local(label+"_normal")
        rough_path=local(label+"_rough")
        color=sample(import_texture(color_path,"T_"+label+"_Color"),detail_uv,"color") if color_path else default_color
        normal=sample(import_texture(normal_path,"T_"+label+"_Normal","normal"),detail_uv,"normal") if normal_path else vector(0,0,1)
        rough=(sample(import_texture(rough_path,"T_"+label+"_Rough","mask"),detail_uv,"mask"),"R") if rough_path else const(default_rough)
        return color,normal,rough
    grass_color,grass_normal,grass_rough=maps("grass",180,.88,palette)
    sand_color,sand_normal,sand_rough=maps("sand",140,.90,vector(.64,.55,.39))
    wood_color,wood_normal,wood_rough=maps("woodland",250,.96,vector(.11,.075,.035))
    # Preserve the mapped turf tint; modulate it by photographic luminance.
    base=palette
    if local("grass_diff"):
        dot=node(unreal.MaterialExpressionDotProduct)
        link(grass_color,dot,"A","RGB")
        link(vector(.2126,.7152,.0722),dot,"B")
        factor=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionMultiply,dot,const(2.0)),const(.65))
        base=op(unreal.MaterialExpressionMultiply,palette,factor)
    # Subtle mowing stripes on fairways; green has weaker contrast and less normal relief.
    axis=node(unreal.MaterialExpressionComponentMask,r=False,g=True,b=False,a=False)
    link(xy,axis,"Input")
    stripe=node(unreal.MaterialExpressionSine,period=1.0)
    link(op(unreal.MaterialExpressionDivide,axis,const(450.0)),stripe,"Input")
    base=op(unreal.MaterialExpressionMultiply,base,op(unreal.MaterialExpressionAdd,const(1.0),
        op(unreal.MaterialExpressionMultiply,op(unreal.MaterialExpressionMultiply,stripe,const(.045)),fairway)))
    base=lerp(base,sand_color,sand)
    base=lerp(base,wood_color,wood)
    base=lerp(base,vector(.23,.20,.15),path)
    # Broad low-contrast variations break repetitive ground texture tiling.
    macro=node(unreal.MaterialExpressionDotProduct)
    link(xy,macro,"A")
    link(vec2(.00063,.00041),macro,"B")
    slow=node(unreal.MaterialExpressionSine,period=1.0)
    link(macro,slow,"Input")
    macro_factor=op(unreal.MaterialExpressionAdd,const(1.0),op(unreal.MaterialExpressionMultiply,slow,const(.035)))
    base=op(unreal.MaterialExpressionMultiply,base,macro_factor)
    # Collar stays greener and smoother than adjacent rough; the wet bank
    # darkens subtly, rather than becoming an artificial hard-edged mud band.
    base=lerp(base,op(unreal.MaterialExpressionMultiply,base,vector(.88,.99,.79)),collar)
    base=lerp(base,op(unreal.MaterialExpressionMultiply,base,const(.83)),lip)
    base=lerp(base,op(unreal.MaterialExpressionMultiply,base,vector(.64,.70,.65)),wet)
    # Water here is intentionally creek-bed color, not an actual water surface.
    base=lerp(base,vector(.045,.075,.055),water)
    short_normal=lerp(grass_normal,vector(0,0,1),const(.78))
    normal=lerp(grass_normal,short_normal,green)
    normal=lerp(normal,short_normal,collar)
    normal=lerp(normal,sand_normal,sand)
    normal=lerp(normal,wood_normal,wood)
    normal=lerp(normal,vector(0,0,1),path)
    normal=lerp(normal,vector(0,0,1),water)
    rough=lerp(grass_rough,sand_rough,sand)
    rough=lerp(rough,wood_rough,wood)
    rough=lerp(rough,const(.86),path)
    rough=lerp(rough,const(.72),wet)
    rough=lerp(rough,const(.91),water)
    assign(base,unreal.MaterialProperty.MP_BASE_COLOR)
    assign(normal,unreal.MaterialProperty.MP_NORMAL)
    assign(rough,unreal.MaterialProperty.MP_ROUGHNESS)
    # Optional artist-provided LandscapeGrassType assets; the engine streams
    # instances according to each asset's density, mesh LODs and cull distances.
    grass_specs=[]
    exclusions=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionAdd,sand,wood),
                  op(unreal.MaterialExpressionAdd,water,path))
    short=op(unreal.MaterialExpressionAdd,fairway,green)
    rough_weight=op(unreal.MaterialExpressionSubtract,const(1.0),
                    op(unreal.MaterialExpressionAdd,exclusions,short))
    rough_weight=op(unreal.MaterialExpressionMax,rough_weight,const(0.0))
    rough_weight=op(unreal.MaterialExpressionMultiply,rough_weight,op(unreal.MaterialExpressionSubtract,const(1.0),collar))
    rough_weight=op(unreal.MaterialExpressionMultiply,rough_weight,op(unreal.MaterialExpressionSubtract,const(1.0),lip))
    for key,label,weight,mesh_key,density,start,end in (
            ("AIGOLFER_ROUGH_GRASS_TYPE","Rough",rough_weight,"AIGOLFER_ROUGH_GRASS_MESH",450.0,2500,4500),
            ("AIGOLFER_FAIRWAY_GRASS_TYPE","Fairway",fairway,"AIGOLFER_FAIRWAY_GRASS_MESH",650.0,1500,3000)):
        asset_path=os.environ.get(key)
        if asset_path:
            gt=unreal.EditorAssetLibrary.load_asset(asset_path)
            if not isinstance(gt,unreal.LandscapeGrassType):
                raise RuntimeError(key+" must identify a LandscapeGrassType")
            grass_specs.append((label,gt,weight))
        else:
            gt=grass_type(label,mesh_key,density,start,end)
            if gt:
                grass_specs.append((label,gt,weight))
    if grass_specs:
        grass_out=node(unreal.MaterialExpressionLandscapeGrassOutput)
        inputs=[]
        for label,gt,weight in grass_specs:
            entry=unreal.GrassInput()
            entry.set_editor_property("name",label)
            entry.set_editor_property("grass_type",gt)
            inputs.append(entry)
        grass_out.set_editor_property("grass_types",inputs)
        for label,gt,weight in grass_specs:
            if isinstance(weight,tuple):
                link(weight[0],grass_out,label,weight[1])
            else:
                link(weight,grass_out,label)
    mel.recompile_material(mat)
    return mat


def bridge_material(deck=False):
    override=os.environ.get("AIGOLFER_BRIDGE_DECK_MATERIAL" if deck else "AIGOLFER_BRIDGE_MATERIAL")
    if override:
        mat=unreal.EditorAssetLibrary.load_asset(override)
        if not isinstance(mat,unreal.MaterialInterface):
            raise RuntimeError("Invalid bridge material override")
        return mat
    name="M_HoganTurf" if deck else "M_HoganMasonry"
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
            prop(obj,"R" if kind=="mask" else "RGB",property)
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


def bridge_deck_material():
    override=os.environ.get("AIGOLFER_BRIDGE_DECK_MATERIAL")
    if override:
        mat=unreal.EditorAssetLibrary.load_asset(override)
        if not isinstance(mat,unreal.MaterialInterface):
            raise RuntimeError("Invalid bridge deck material override")
        return mat
    name="M_HoganTurfDeck"
    target=ASSET_ROOT+"/"+name
    if unreal.EditorAssetLibrary.does_asset_exist(target):
        return unreal.EditorAssetLibrary.load_asset(target)
    mat=assets.create_asset(name,ASSET_ROOT,unreal.Material,unreal.MaterialFactoryNew())
    if not mat:
        raise RuntimeError("Cannot create bridge turf material")
    folder=Path(os.environ.get("AIGOLFER_MATERIALS_DIR",str(ROOT/"data/materials")))
    def connect(obj,output,prop):
        if not mel.connect_material_property(obj,output,prop):
            raise RuntimeError("Bridge turf material connection failed")
    for suffix,kind,prop,default in (
        ("diff","color",unreal.MaterialProperty.MP_BASE_COLOR,(.07,.15,.035)),
        ("normal","normal",unreal.MaterialProperty.MP_NORMAL,(0,0,1)),
        ("rough","mask",unreal.MaterialProperty.MP_ROUGHNESS,.86)):
        f=next((folder/("grass_"+suffix+ext) for ext in (".jpg",".png") if (folder/("grass_"+suffix+ext)).is_file()),None)
        if f:
            tex=import_texture(f,"T_Deck_"+suffix,kind)
            obj=mel.create_material_expression(mat,unreal.MaterialExpressionTextureSample)
            obj.set_editor_property("texture",tex)
            obj.set_editor_property("sampler_type",{"color":unreal.MaterialSamplerType.SAMPLERTYPE_COLOR,
                "normal":unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL,"mask":unreal.MaterialSamplerType.SAMPLERTYPE_MASKS}[kind])
            connect(obj,"R" if kind=="mask" else "RGB",prop)
        elif isinstance(default,tuple):
            obj=mel.create_material_expression(mat,unreal.MaterialExpressionConstant3Vector)
            obj.set_editor_property("constant",unreal.LinearColor(*default,1))
            connect(obj,"",prop)
        else:
            obj=mel.create_material_expression(mat,unreal.MaterialExpressionConstant)
            obj.set_editor_property("r",default)
            connect(obj,"",prop)
    mel.recompile_material(mat)
    return mat


def place_bridge(landscape):
    if not m.get("bridge"):
        unreal.log_warning("No verified bridge coordinates; Hogan Bridge omitted")
        return
    data=json.loads((DATA/m["bridge"]).read_text())
    center,extent=landscape.get_actor_bounds(False)
    origin_z=landscape.get_actor_location().z
    x,y,z=data["center_cm"]
    material=bridge_material()
    deck=bridge_deck_material()
    if not data.get("stone_index_count"):
        raise RuntimeError("Regenerate course assets for the separate bridge deck geometry")
    actor=actors.spawn_actor_from_class(unreal.GolfBridge,
        unreal.Vector(center.x+x,center.y+y,origin_z+z),
        unreal.Rotator(roll=0,pitch=0,yaw=data["yaw_deg"]))
    if not actor:
        raise RuntimeError("Bridge actor spawn failed")
    actor.set_actor_label("AI Golfer - Hogan Bridge")
    if not actor.build_bridge([unreal.Vector(*v) for v in data["vertices_cm"]],
        data["triangles"],[unreal.Vector(*v) for v in data["normals"]],
        [unreal.Vector2D(*v) for v in data["uv"]],material,int(data["stone_index_count"]),deck):
        actors.destroy_actor(actor)
        raise RuntimeError("Invalid exported bridge mesh")
    unreal.log("Hogan Bridge approximation placed; verify deck meets banks and collision")


mat = material()
landscape = unreal.GolfLandscapeLibrary.import_heightfield(
    str(DATA/m["heightmap_raw"]), int(m["size"]), unreal.Vector(*m["scale"]), mat)
if not landscape:
    raise RuntimeError("Native landscape creation failed; check editor log")
actors.set_selected_level_actors([landscape])
os.environ["AIGOLFER_LANDSCAPE_MANIFEST"] = str(MANIFEST)
runpy.run_path(str(Path(__file__).with_name("setup_hole12.py")),run_name="__main__")

vegetation_module=runpy.run_path(str(Path(__file__).with_name("place_hole12_vegetation.py")))
vegetation_module["place_vegetation"](landscape,MANIFEST)
if os.environ.get("AIGOLFER_SKIP_WATER")!="1":
    water_module=runpy.run_path(str(Path(__file__).with_name("build_hole12_water.py")))
    water_module["build_water_scene"](landscape,MANIFEST)
place_bridge(landscape)
if os.environ.get("AIGOLFER_SKIP_AMBIENCE")!="1":
    audio_module=runpy.run_path(str(Path(__file__).with_name("place_hole12_ambience.py")))
    audio_module["place_ambience"](landscape,MANIFEST)
center,extent=landscape.get_actor_bounds(False)
origin_z=landscape.get_actor_location().z
for index,view in enumerate(m.get("reference_cameras",[])):
    x,y,z=view["location_cm"]
    camera=actors.spawn_actor_from_class(unreal.CameraActor,
        unreal.Vector(center.x+x,center.y+y,origin_z+z),
        unreal.Rotator(roll=0,pitch=view["pitch_deg"],yaw=view["yaw_deg"]))
    if not camera:
        raise RuntimeError("Unable to create reference camera")
    camera.set_actor_label("AI Golfer - "+view["name"])
    camera.set_editor_property("tags",[unreal.Name("AIGolferReference"+str(index))])
    camera.get_component_by_class(unreal.CameraComponent).set_editor_property("field_of_view",view["horizontal_fov_deg"])
unreal.log("Scene built. Inspect terrain alignment and save the level and generated content manually.")
