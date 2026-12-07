"""Import local game-ready vegetation assets and configure scene generation.

Manifest: data/vegetation/assets.json (example in docs/vegetation-assets.example.json).
Requires single-mesh GLB/FBX inputs with baked texture/material references and LODs.
No network access, purchases, or automatic replacement of existing content.
"""
import hashlib
import json
import os
import runpy
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
path=Path(os.environ.get("AIGOLFER_VEGETATION_MANIFEST",str(ROOT/"data/vegetation/assets.json")))
fallback=ROOT/"data/vegetation/assets.generated.json"
if os.environ.get("AIGOLFER_VEGETATION_MANIFEST") and not path.is_file():
    raise RuntimeError("Requested vegetation manifest does not exist: "+str(path))
manifest=json.loads(path.read_text()) if path.is_file() else {"schema_version":1,"assets":[]}
if manifest.get("schema_version")!=1:
    raise RuntimeError("Unsupported vegetation manifest")
entries=[(entry,path.parent) for entry in manifest["assets"]]
if fallback.is_file() and os.environ.get("AIGOLFER_SKIP_GENERATED_TURF")!="1":
    generated=json.loads(fallback.read_text())
    if generated.get("schema_version")!=1:
        raise RuntimeError("Unsupported generated vegetation manifest")
    authored={entry["role"] for entry,_ in entries}
    for entry in generated["assets"]:
        role=entry["role"]
        # Explicit grass mesh/type overrides take precedence over generated fallbacks.
        if role not in authored and not any(os.environ.get("AIGOLFER_"+role.upper()+suffix)
                for suffix in ("_GRASS_MESH","_GRASS_TYPE")):
            entries.append((entry,fallback.parent))
roles={"pine":"AIGOLFER_TREE_MESH","rough":"AIGOLFER_ROUGH_GRASS_MESH","fringe":"AIGOLFER_FRINGE_GRASS_MESH",
       "fairway":"AIGOLFER_FAIRWAY_GRASS_MESH",
       "broadleaf":"AIGOLFER_BROADLEAF_MESH",
       "azalea_pink":"AIGOLFER_AZALEA_PINK_MESH",
       "azalea_white":"AIGOLFER_AZALEA_WHITE_MESH",
       "azalea_magenta":"AIGOLFER_AZALEA_MAGENTA_MESH",
       "camellia_rose":"AIGOLFER_CAMELLIA_ROSE_MESH"}
hole_roles=("dogwood","goldenbell","chinesefir","firethorn","redbud","nandina","holly",
            "teaolive","pinkdogwood","peach","crabapple","magnolia","juniper","pampas","jasmine","cherry")
roles.update({role:"AIGOLFER_HOLE_"+role.upper()+"_MESH" for role in hole_roles})
tools=unreal.AssetToolsHelpers.get_asset_tools()
mesh_editor=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
if not hasattr(unreal,"GolfLandscapeLibrary"):
    raise RuntimeError("Rebuild the editor module before importing vegetation")
seen=set()
configured={}
selected_roles=set(os.environ.get("AIGOLFER_VEGETATION_ROLES","").split(","))-{""}
for entry,source_root in entries:
    role=entry["role"]
    if selected_roles and role not in selected_roles:
        continue
    if role not in roles or role in seen:
        raise RuntimeError("Invalid or duplicate vegetation role: "+role)
    seen.add(role)
    if not entry.get("generated_turf") and role in ("rough","fairway","fringe"):
        os.environ.pop("AIGOLFER_GENERATED_"+role.upper(),None)
    if not all(entry.get(k) for k in ("source_url","license")):
        raise RuntimeError("Missing asset provenance: "+role)
    if entry.get("existing_unreal_mesh"):
        mesh=unreal.EditorAssetLibrary.load_asset(entry["existing_unreal_mesh"])
        if not isinstance(mesh,unreal.StaticMesh):
            raise RuntimeError("Existing asset is not a Static Mesh: "+role)
        configured[roles[role]]=mesh.get_path_name().split(".")[0]
        count=unreal.GolfLandscapeLibrary.count_mesh_triangles(mesh,0)
        limit=30000 if role in ("pine","broadleaf") else 12000 if (role.startswith(("azalea","camellia")) or role in hole_roles) else 256
        if count<=0 or count>limit:
            raise RuntimeError(f"{role} mesh exceeds initial geometry budget ({count} vs {limit})")
        unreal.log(f"{role}: {count} triangles; using licensed existing Unreal mesh")
        continue
    if not all(entry.get(k) for k in ("file","sha256")):
        raise RuntimeError("Missing source file/hash: "+role)
    source=(source_root/entry["file"]).resolve()
    if not source.is_relative_to(source_root.resolve()) or source.suffix.lower() not in (".glb",".fbx"):
        raise RuntimeError("Use a local GLB/FBX beneath the manifest directory")
    if not source.is_file() or source.stat().st_size>250*1024*1024:
        raise RuntimeError("Missing or oversized optimized asset: "+str(source))
    if hashlib.sha256(source.read_bytes()).hexdigest().lower()!=entry["sha256"].lower():
        raise RuntimeError("Asset hash mismatch: "+str(source))
    generated=bool(entry.get("generated_turf"))
    if generated and role not in ("rough","fairway","fringe"):
        raise RuntimeError("Generated turf must be a grass role")
    preview=bool(entry.get("preview_tree"))
    if preview and (generated or role not in ("pine","broadleaf")):
        raise RuntimeError("Preview trees must be pine or broadleaf")
    dest="/Game/AIGolfer/Vegetation/"+("Preview/"+role if preview else "Generated/"+role if generated else role)
    revision=entry.get("asset_revision")
    if revision:
        if not isinstance(revision,str) or not revision.replace("_","").isalnum():
            raise RuntimeError("Invalid asset revision")
        dest += "/"+revision
    mesh_path=entry.get("mesh_asset_path")
    if mesh_path and not mesh_path.startswith(dest+"/"):
        raise RuntimeError("Mesh asset path must be in "+dest)
    existing=unreal.EditorAssetLibrary.list_assets(dest,recursive=True,include_folder=False) if unreal.EditorAssetLibrary.does_directory_exist(dest) else []
    if existing:
        objects=[unreal.EditorAssetLibrary.load_asset(p) for p in existing]
    else:
        task=unreal.AssetImportTask()
        task.set_editor_property("filename",str(source))
        task.set_editor_property("destination_path",dest)
        task.set_editor_property("automated",True)
        task.set_editor_property("replace_existing",False)
        task.set_editor_property("save",False)
        tools.import_asset_tasks([task])
        objects=task.get_objects()
    meshes=[a for a in objects if isinstance(a,unreal.StaticMesh)]
    if mesh_path:
        meshes=[a for a in meshes if a.get_path_name().split(".")[0]==mesh_path]
    if len(meshes)!=1:
        raise RuntimeError("Expected one mesh for "+role+"; merge source mesh or specify mesh_asset_path")
    mesh=meshes[0]
    limit=30000 if role in ("pine","broadleaf") else 12000 if (role.startswith(("azalea","camellia")) or role in hole_roles) else 256
    triangles=unreal.GolfLandscapeLibrary.count_mesh_triangles(mesh,0)
    if triangles<=0 or triangles>limit:
        raise RuntimeError(f"{role} mesh exceeds initial geometry budget ({triangles} > {limit}); optimize before use")
    if entry.get("flower_mesh"):
        azalea=role.startswith("azalea_") and revision in ("bloom_v1","bloom_v2","augusta_garden_v1")
        camellia=role=="camellia_rose" and revision in ("camellia_v1","augusta_garden_v1")
        hole_botany=role in hole_roles and revision in ("hole_botany_v1","augusta_garden_v1")
        if not (azalea or camellia or hole_botany):
            raise RuntimeError("Invalid flowering shrub mesh revision")
        module=runpy.run_path(str(Path(__file__).with_name("azalea_material.py")))
        mesh.set_material(0,module["material"](revision))
    if entry.get("pebble_cypress"):
        if role!="pine" or preview or revision not in tuple("pebble_cypress_v1_"+form
                for form in ("swept","spreading","upright")) or triangles>3000:
            raise RuntimeError("Invalid Pebble cypress asset")
        runpy.run_path(str(Path(__file__).with_name("augusta_pine_materials.py")))["apply"](mesh,source_root)
    if entry.get("augusta_pine_needles"):
        if role!="pine" or preview or revision not in tuple(
                prefix+form for prefix in ("augusta_pine_v2_","augusta_pine_v2_stable_","augusta_pine_v3_crown_",
                                           "augusta_pine_v4_spray_")
                for form in ("column","ridge","fan")):
            raise RuntimeError("Invalid textured Augusta pine form")
        if triangles>3600 or not 2<=len(mesh.get_editor_property("static_materials"))<=3:
            raise RuntimeError("Textured pines require up to 3,600 triangles and two close-view materials")
        module=runpy.run_path(str(Path(__file__).with_name("augusta_pine_materials.py")))
        module["apply"](mesh,source_root,preserve_alpha=revision.startswith("augusta_pine_v4_spray_"))
    if entry.get("augusta_pine_far"):
        if role!="pine" or preview or revision not in (
                "augusta_pine_far_v2_column","augusta_pine_far_v2_ridge","augusta_pine_far_v2_fan",
                "augusta_pine_far_v4_column","augusta_pine_far_v4_ridge","augusta_pine_far_v4_fan"):
            raise RuntimeError("Invalid Augusta pine distance mesh")
        if triangles>400 or len(mesh.get_editor_property("static_materials"))!=1:
            raise RuntimeError("Distant pines require at most 400 opaque triangles")
        module=runpy.run_path(str(Path(__file__).with_name("polygon_tree_material.py")))
        mesh.set_material(0,module["material"]())
    if entry.get("augusta_pine"):
        if role!="pine" or preview or revision not in (
                "augusta_pine_v1_column","augusta_pine_v1_ridge","augusta_pine_v1_fan"):
            raise RuntimeError("Invalid Augusta pine form")
        if triangles>3200 or len(mesh.get_editor_property("static_materials"))!=1:
            raise RuntimeError("Augusta pines require at most 3,200 triangles and one material")
        module=runpy.run_path(str(Path(__file__).with_name("polygon_tree_material.py")))
        mesh.set_material(0,module["material"]())
    if entry.get("polygon_tree"):
        if not preview or revision!="polygon_v1":
            raise RuntimeError("Invalid polygon tree revision")
        module=runpy.run_path(str(Path(__file__).with_name("polygon_tree_material.py")))
        mesh.set_material(0,module["material"]())
    if entry.get("foliage_card_mesh"):
        if revision!="canopy_v2" or role not in ("pine","broadleaf"):
            raise RuntimeError("Unexpected canopy revision or role")
        module=runpy.run_path(str(Path(__file__).with_name("canopy_material.py")))
        module["apply"](mesh,role,source_root)
    lod_count=mesh_editor.get_lod_count(mesh)
    if entry.get("generate_lods") and lod_count<3:
        if (role not in ("pine","broadleaf") and not entry.get("flower_mesh")) or not revision:
            raise RuntimeError("Automatic LODs require a versioned tree or flower asset")
        # Preserve more of the needle cards and delay the far switch until
        # the crown covers fewer pixels. The close geometry/material are unchanged.
        stable_pine=entry.get("augusta_pine_needles") and revision.startswith(("augusta_pine_v2_stable_","augusta_pine_v3_crown_",
                                 "augusta_pine_v4_spray_")) or entry.get("pebble_cypress")
        options=unreal.StaticMeshReductionOptions(auto_compute_lod_screen_size=False,
            reduction_settings=[unreal.StaticMeshReductionSettings(percent_triangles=p,screen_size=d)
                for p,d in (((1.,1.),(.32,.19),(.11,.07)) if entry.get("augusta_pine")
                            else ((1.,1.),(.58,.16),(.36,.05)) if stable_pine
                            else ((1.,1.),(.43,.22),(.16,.085)) if entry.get("augusta_pine_needles")
                            else ((1.,1.),(.45,.25),(.15,.08)))])
        mesh_editor.set_lods(mesh,options)
        lod_count=mesh_editor.get_lod_count(mesh)
        if lod_count<3:
            raise RuntimeError("LOD generation failed for "+role)
    if role in ("pine","broadleaf") and lod_count<3 and not entry.get("foliage_card_mesh") and not entry.get("augusta_pine_far"):
        unreal.log_warning("Pine mesh has fewer than three LODs; configure reduction or authored LODs before performance testing")
    unreal.log(f"{role}: {triangles} triangles at LOD0, {lod_count} LODs")
    if generated:
        # Reapply the versioned project-generated material even after a partial import.
        # Authored vegetation is unaffected.
        module=runpy.run_path(str(Path(__file__).with_name("build_turf_material.py")))
        if revision=="textured_v1":
            texture=(source_root/entry["blade_texture"]).resolve()
            if not texture.is_relative_to(source_root.resolve()) or not texture.is_file():
                raise RuntimeError("Invalid blade texture path")
            if hashlib.sha256(texture.read_bytes()).hexdigest()!=entry["dependencies"][entry["blade_texture"]]:
                raise RuntimeError("Blade texture hash mismatch")
            mesh.set_material(0,module["turf_material"](role,texture))
        else:
            mesh.set_material(0,module["turf_material"]())
        os.environ["AIGOLFER_GENERATED_"+role.upper()]="1"
    if role in ("pine","broadleaf") and mesh.get_path_name().startswith("/Game/AIGolfer/Vegetation/"):
        repair=runpy.run_path(str(Path(__file__).with_name("repair_tree_materials.py")))
        repair["enable"](mesh,save=False)
    # Save only after explicit user action in editor.
    configured[roles[role]]=mesh.get_path_name().split(".")[0]
for key,value in configured.items():
    os.environ[key]=value
    unreal.log(key+"="+value)
unreal.log("Vegetation configured for current editor session; inspect material alpha, normals and LODs before saving.")
