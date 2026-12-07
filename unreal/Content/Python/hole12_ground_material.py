"""Shared generated landscape material, without level mutations."""
import json
import hashlib
import math
import os
from pathlib import Path
import runpy
import unreal

ROOT = Path(unreal.Paths.project_dir()).resolve().parent
MANIFEST = Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",
    str(ROOT / "data/unreal/hole12/landscape.json"))).resolve()
DATA = MANIFEST.parent
m = json.loads(MANIFEST.read_text())
ASSET_ROOT = os.environ.get("AIGOLFER_GENERATED_ROOT", "/Game/AIGolfer/Generated/Hole12")
PEBBLE_VISUAL = (m.get("course_id") in {"pebble-front-nine", "pebble-back-nine"}
                 and os.environ.get("AIGOLFER_PEBBLE_VISUAL_GROUND") == "1")
BENCHMARK = not PEBBLE_VISUAL and os.environ.get("AIGOLFER_BENCHMARK_TURF") == "1"
TEXTURED = BENCHMARK and os.environ.get("AIGOLFER_TEXTURED_TURF") == "1"
VISUAL = not PEBBLE_VISUAL and os.environ.get("AIGOLFER_VISUAL_GROUND") == "1"
# Foreground-only geometric grass; PBR ground supplies all distant detail.
VISUAL_GRASS = {"Rough":(180.,800,1200),"Fairway":(90.,300,500),"Fringe":(140.,500,800)}
actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
assets = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary

import_texture=runpy.run_path(str(Path(__file__).with_name("hole12_texture.py")))["import_texture"]


def grass_type(label, mesh_key, density, cull_start, cull_end):
    """Create a reusable native grass asset from an artist-imported mesh."""
    mesh_path=os.environ.get(mesh_key)
    if os.environ.get("AIGOLFER_GENERATED_"+label.upper())=="1":
        density,cull_start,cull_end=(60.0,1500,2200) if label=="Rough" else (90.0,900,1500)
        if BENCHMARK:
            density,cull_start,cull_end=(180.0,900,1400) if label=="Rough" else (240.0,600,1000)
    if TEXTURED:
        density,cull_start,cull_end={"Rough":(280.,800,1400),"Fairway":(340.,450,900),"Fringe":(300.,550,1000)}[label]
    if VISUAL:
        density,cull_start,cull_end=VISUAL_GRASS[label]
    if not mesh_path:
        return None
    mesh=unreal.EditorAssetLibrary.load_asset(mesh_path)
    if not isinstance(mesh,unreal.StaticMesh):
        raise RuntimeError(mesh_key+" must identify an imported Static Mesh")
    signature=hashlib.sha256(f"{mesh_path}:{density}:{cull_start}:{cull_end}".encode()).hexdigest()[:12]
    name="GT_"+label+"_"+signature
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
    # Version the generated graph by input textures and vegetation settings.
    # Artist-owned assets remain unchanged; a new export gets a new material.
    signature=hashlib.sha256(json.dumps(m["surface_extent_cm"]).encode())
    for filename in (m["surface_texture"],"mask_non_turf.png","mask_turf.png","mask_detail.png"):
        signature.update((DATA/filename).read_bytes())
    source=Path(os.environ.get("AIGOLFER_MATERIALS_DIR",str(ROOT/"data/materials")))
    if PEBBLE_VISUAL:
        overlay=DATA/"pebble_visual_v2"
        info=json.loads((overlay/"manifest.json").read_text())
        weights=(overlay/"turf.png").read_bytes()
        if (info.get("schema_version")!=2
                or info.get("layout_sha256")!=hashlib.sha256(MANIFEST.read_bytes()).hexdigest()
                or info.get("surface_sha256")!=hashlib.sha256((DATA/m["surface_texture"]).read_bytes()).hexdigest()
                or info.get("texture_sha256")!=hashlib.sha256(weights).hexdigest()):
            raise RuntimeError("Pebble visual weights do not match the terrain export")
        signature.update(weights)
    if VISUAL:
        # Force a new generated material, leaving the old material and its grass assets intact.
        signature.update(json.dumps(VISUAL_GRASS,sort_keys=True).encode())
        vm=DATA/"visual_v1"
        info=json.loads((vm/"manifest.json").read_text())
        if info["layout_sha256"]!=hashlib.sha256(MANIFEST.read_bytes()).hexdigest():
            raise RuntimeError("Visual masks do not match the terrain export")
        for filename in ("non_turf.png","turf.png"):
            raw=(vm/filename).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=info["files"][filename]:
                raise RuntimeError("Invalid visual mask hash")
            signature.update(raw)
    for label in ("grass","sand","woodland"):
        for suffix in ("diff","normal","rough"):
            path=next((source/(label+"_"+suffix+ext) for ext in (".jpg",".png") if (source/(label+"_"+suffix+ext)).is_file()),None)
            if VISUAL and path is None:
                raise RuntimeError("Required visual material missing: "+label+"_"+suffix)
            if path:
                signature.update(path.name.encode())
                signature.update(path.read_bytes())
    for key in ("ROUGH_GRASS_TYPE","FAIRWAY_GRASS_TYPE","ROUGH_GRASS_MESH","FAIRWAY_GRASS_MESH","GENERATED_ROUGH","GENERATED_FAIRWAY"):
        signature.update((key+"="+os.environ.get("AIGOLFER_"+key,"")).encode())
    if BENCHMARK:
        signature.update(str(m["player_start"]["yaw_deg"]).encode())
    if TEXTURED:
        signature.update(os.environ.get("AIGOLFER_FRINGE_GRASS_MESH","").encode())
    name = ("M_PebbleGround_V2_" if PEBBLE_VISUAL else "M_GolfGround_V9_" if VISUAL else "M_GolfGround_V8_" if TEXTURED else "M_GolfGround_V7_" if BENCHMARK else "M_GolfGround_V6_")+signature.hexdigest()[:12]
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
            raise RuntimeError(f"Material expression connection failed: {a.get_class().get_name()} output {output!r} -> {b.get_class().get_name()} input {pin!r}")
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
                 "distance":unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR,
                 "normal":unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL}[kind]
        obj=node(unreal.MaterialExpressionTextureSample, texture=tex, sampler_type=sampler)
        link(uv,obj,"UVs")
        return obj
    def assign(obj,prop,output=""):
        if not mel.connect_material_property(obj,output,prop):
            raise RuntimeError("Material property connection failed")
    world=node(unreal.MaterialExpressionWorldPosition)
    xy=node(unreal.MaterialExpressionComponentMask,r=True,g=True,b=False,a=False)
    link(world,xy,"")
    width,depth=m["surface_extent_cm"]
    uv=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionDivide,xy,vec2(width,depth)),vec2(.5,.5))
    if not PEBBLE_VISUAL:
        palette=sample(import_texture(DATA/m["surface_texture"],"T_Surface",clamp=True),uv,"color")
    mask_files=m.get("material_masks",{})
    if "mask_non_turf.png" not in mask_files or "mask_turf.png" not in mask_files:
        raise RuntimeError("Regenerate landscape export with scripts/prepare-unreal-hole12.sh")
    non_turf=sample(import_texture(DATA/"mask_non_turf.png","T_NonTurfMasks",kind="mask",clamp=True),uv,"mask")
    turf=sample(import_texture(DATA/"mask_turf.png","T_TurfMasks",kind="mask",clamp=True),uv,"mask")
    sand,wood,water=(non_turf,"R"),(non_turf,"G"),(non_turf,"B")
    fairway,green,path=(turf,"R"),(turf,"G"),(turf,"B")
    if VISUAL:
        a=sample(import_texture(DATA/"visual_v1/non_turf.png","T_VisualNonTurf",kind="distance",clamp=True),uv,"distance")
        b=sample(import_texture(DATA/"visual_v1/turf.png","T_VisualTurf",kind="distance",clamp=True),uv,"distance")
        def edge(channel):
            # 0.5 is the geometric boundary; ~0.08 m transition, independent of texture grid.
            value=op(unreal.MaterialExpressionAdd,op(unreal.MaterialExpressionMultiply,
                op(unreal.MaterialExpressionSubtract,channel,const(.5)),const(16.0)),const(.5))
            sat=node(unreal.MaterialExpressionSaturate)
            link(value,sat,"")
            return sat
        sand,wood,water=(edge((a,c)) for c in "RGB")
        fairway,green,path=(edge((b,c)) for c in "RGB")
        palette=lerp(lerp(vector(.043,.092,.016),vector(.066,.143,.026),fairway),vector(.075,.157,.034),green)
    if PEBBLE_VISUAL:
        weights=sample(import_texture(DATA/"pebble_visual_v2/turf.png","T_PebbleTurf",
                                      kind="distance",clamp=True),uv,"distance")
        fairway,green,wood=(weights,"R"),(weights,"G"),(weights,"B")
        # Linear color. Contrast comes primarily from mowing, not bright course-map patches.
        palette=lerp(lerp(vector(.070,.109,.044),vector(.099,.160,.056),fairway),
                     vector(.103,.158,.059),green)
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
    grass_color,grass_normal,grass_rough=maps("grass",95 if VISUAL else 180,.88,palette)
    sand_color,sand_normal,sand_rough=maps("sand",65 if VISUAL else 140,.90,vector(.86,.84,.80))
    # White quartz sand: retain subtle grayscale photographic grain, not its tan hue.
    if local("sand_diff"):
        grain=node(unreal.MaterialExpressionDotProduct)
        link(sand_color,grain,"A")
        link(vector(.2126,.7152,.0722),grain,"B")
        white=op(unreal.MaterialExpressionAdd,const(.44 if VISUAL else .72),op(unreal.MaterialExpressionMultiply,grain,const(.45 if VISUAL else .22)))
        sand_color=op(unreal.MaterialExpressionMultiply,vector(1.,.99,.96),white)
    sand_normal=lerp(sand_normal,vector(0,0,1),const(.25 if VISUAL else .65))
    sand_rough=lerp(sand_rough,const(.86),const(.65))
    wood_color,wood_normal,wood_rough=maps("woodland",250,.96,vector(.11,.075,.035))
    if PEBBLE_VISUAL:
        wood_color=lerp(vector(.083,.087,.047),wood_color,const(.27))
    # Preserve the mapped turf tint; modulate it by photographic luminance.
    base=palette
    if local("grass_diff"):
        dot=node(unreal.MaterialExpressionDotProduct)
        link(grass_color,dot,"A")
        link(vector(.2126,.7152,.0722),dot,"B")
        factor=op(unreal.MaterialExpressionAdd,
            op(unreal.MaterialExpressionMultiply,dot,const(.34 if PEBBLE_VISUAL else 2.7 if VISUAL else 2.0)),
            const(.9 if PEBBLE_VISUAL else .42 if VISUAL else .65))
        base=op(unreal.MaterialExpressionMultiply,palette,factor)
    # Benchmark uses finer-scale photographic detail on closely mown turf.
    if BENCHMARK and local("grass_diff"):
        fine_uv=op(unreal.MaterialExpressionDivide,xy,const(24.0 if VISUAL else 45.0))
        fine=sample(import_texture(local("grass_diff"),"T_grass_Color"),fine_uv,"color")
        luminance=node(unreal.MaterialExpressionDotProduct)
        link(fine,luminance,"A")
        link(vector(.2126,.7152,.0722),luminance,"B")
        fine_factor=op(unreal.MaterialExpressionAdd,const(.52 if VISUAL else .82),op(unreal.MaterialExpressionMultiply,luminance,const(2.0 if VISUAL else .65)))
        base=lerp(base,op(unreal.MaterialExpressionMultiply,palette,fine_factor),fairway)
        green_factor=lerp(const(1.0),fine_factor,const(.85 if VISUAL else .4))
        base=lerp(base,op(unreal.MaterialExpressionMultiply,palette,green_factor),green)
    # Pebble mowing is baked into the existing weight texture.
    if not PEBBLE_VISUAL:
        # Mowing pattern aligned with the mapped playing direction in the benchmark.
        if BENCHMARK:
            yaw=math.radians(m["player_start"]["yaw_deg"])
            axis=node(unreal.MaterialExpressionDotProduct)
            link(xy,axis,"A")
            link(vec2(math.cos(yaw),math.sin(yaw)),axis,"B")
        else:
            axis=node(unreal.MaterialExpressionComponentMask,r=False,g=True,b=False,a=False)
            link(xy,axis,"")
        stripe=node(unreal.MaterialExpressionSine,period=1.0)
        link(op(unreal.MaterialExpressionDivide,axis,const(900.0 if BENCHMARK else 450.0)),stripe,"")
        base=op(unreal.MaterialExpressionMultiply,base,op(unreal.MaterialExpressionAdd,const(1.0),
            op(unreal.MaterialExpressionMultiply,op(unreal.MaterialExpressionMultiply,stripe,const(.014 if PEBBLE_VISUAL else .065 if BENCHMARK else .045)),fairway)))
    base=lerp(base,sand_color,sand)
    base=lerp(base,wood_color,wood)
    base=lerp(base,vector(.23,.20,.15),path)
    if not PEBBLE_VISUAL:
        # Broad low-contrast variations break repetitive ground texture tiling.
        macro=node(unreal.MaterialExpressionDotProduct)
        link(xy,macro,"A")
        link(vec2(.00063,.00041),macro,"B")
        slow=node(unreal.MaterialExpressionSine,period=1.0)
        link(macro,slow,"")
        macro_factor=op(unreal.MaterialExpressionAdd,const(1.0),op(unreal.MaterialExpressionMultiply,slow,const(.018 if PEBBLE_VISUAL else .035)))
        base=op(unreal.MaterialExpressionMultiply,base,macro_factor)
    # Collar stays greener and smoother than adjacent rough; the wet bank
    # darkens subtly, rather than becoming an artificial hard-edged mud band.
    if not PEBBLE_VISUAL:
        base=lerp(base,op(unreal.MaterialExpressionMultiply,base,vector(.93,.99,.88) if TEXTURED else vector(.88,.99,.79)),collar)
    if not VISUAL:
        base=lerp(base,op(unreal.MaterialExpressionMultiply,base,const(.83)),lip)
    base=lerp(base,op(unreal.MaterialExpressionMultiply,base,vector(.64,.70,.65)),wet)
    # Water here is intentionally creek-bed color, not an actual water surface.
    base=lerp(base,vector(.045,.075,.055),water)
    short_normal=lerp(grass_normal,vector(0,0,1),const(.78))
    if BENCHMARK and local("grass_normal"):
        detail_normal=sample(import_texture(local("grass_normal"),"T_grass_Normal","normal"),op(unreal.MaterialExpressionDivide,xy,const(45.0)),"normal")
        short_normal=lerp(detail_normal,vector(0,0,1),const(.55 if VISUAL else .88))
        grass_normal=lerp(grass_normal,lerp(detail_normal,vector(0,0,1),const(.25 if VISUAL else .55)),fairway)
    normal=lerp(grass_normal,short_normal,green)
    if not PEBBLE_VISUAL:
        normal=lerp(normal,lerp(grass_normal,short_normal,const(.65)) if TEXTURED else short_normal,collar)
    normal=lerp(normal,sand_normal,sand)
    normal=lerp(normal,wood_normal,wood)
    normal=lerp(normal,vector(0,0,1),path)
    normal=lerp(normal,vector(0,0,1),water)
    if BENCHMARK:
        grass_rough=lerp(grass_rough,const(.83),fairway)
        grass_rough=lerp(grass_rough,const(.79),green)
        if TEXTURED:
            grass_rough=lerp(grass_rough,const(.82),collar)
    rough=lerp(grass_rough,sand_rough,sand)
    rough=lerp(rough,wood_rough,wood)
    rough=lerp(rough,const(.86),path)
    rough=lerp(rough,const(.72),wet)
    rough=lerp(rough,const(.91),water)
    assign(base,unreal.MaterialProperty.MP_BASE_COLOR)
    assign(normal,unreal.MaterialProperty.MP_NORMAL)
    assign(rough,unreal.MaterialProperty.MP_ROUGHNESS)
    if PEBBLE_VISUAL:
        # Ground-only shading: no geometry, grass outputs or instances.
        mel.recompile_material(mat)
        return mat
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
    fairway_weight=fairway
    if TEXTURED:
        fairway_weight=op(unreal.MaterialExpressionMultiply,fairway,op(unreal.MaterialExpressionSubtract,const(1.0),collar))
        fairway_weight=op(unreal.MaterialExpressionMultiply,fairway_weight,op(unreal.MaterialExpressionSubtract,const(1.0),lip))
        fringe_weight=op(unreal.MaterialExpressionMultiply,collar,op(unreal.MaterialExpressionSubtract,const(1.0),green))
        fringe_weight=op(unreal.MaterialExpressionMultiply,fringe_weight,op(unreal.MaterialExpressionSubtract,const(1.0),lip))
    specs=(
            ("AIGOLFER_ROUGH_GRASS_TYPE","Rough",rough_weight,"AIGOLFER_ROUGH_GRASS_MESH",450.0,2500,4500),
            ("AIGOLFER_FAIRWAY_GRASS_TYPE","Fairway",fairway_weight,"AIGOLFER_FAIRWAY_GRASS_MESH",650.0,1500,3000))
    if TEXTURED:
        specs+=(("AIGOLFER_FRINGE_GRASS_TYPE","Fringe",fringe_weight,"AIGOLFER_FRINGE_GRASS_MESH",300.,550,1000),)
    for key,label,weight,mesh_key,density,start,end in specs:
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
    if VISUAL and len(grass_specs)!=3:
        raise RuntimeError("Visual ground requires rough, fairway and fringe grass meshes")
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


