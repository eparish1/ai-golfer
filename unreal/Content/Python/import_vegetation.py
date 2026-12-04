"""Import local game-ready vegetation assets and configure scene generation.

Manifest: data/vegetation/assets.json (example in docs/vegetation-assets.example.json).
Requires single-mesh GLB/FBX inputs with baked texture/material references and LODs.
No network access, purchases, or automatic replacement of existing content.
"""
import hashlib
import json
import os
from pathlib import Path
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
path=Path(os.environ.get("AIGOLFER_VEGETATION_MANIFEST",str(ROOT/"data/vegetation/assets.json")))
manifest=json.loads(path.read_text())
if manifest.get("schema_version")!=1:
    raise RuntimeError("Unsupported vegetation manifest")
roles={"pine":"AIGOLFER_TREE_MESH","rough":"AIGOLFER_ROUGH_GRASS_MESH",
       "fairway":"AIGOLFER_FAIRWAY_GRASS_MESH"}
tools=unreal.AssetToolsHelpers.get_asset_tools()
mesh_editor=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
if not hasattr(unreal,"GolfLandscapeLibrary"):
    raise RuntimeError("Rebuild the editor module before importing vegetation")
seen=set()
configured={}
for entry in manifest["assets"]:
    role=entry["role"]
    if role not in roles or role in seen:
        raise RuntimeError("Invalid or duplicate vegetation role: "+role)
    seen.add(role)
    if not all(entry.get(k) for k in ("source_url","license","file","sha256")):
        raise RuntimeError("Missing asset provenance: "+role)
    source=(path.parent/entry["file"]).resolve()
    if not source.is_relative_to(path.parent.resolve()) or source.suffix.lower() not in (".glb",".fbx"):
        raise RuntimeError("Use a local GLB/FBX beneath the manifest directory")
    if not source.is_file() or source.stat().st_size>250*1024*1024:
        raise RuntimeError("Missing or oversized optimized asset: "+str(source))
    if hashlib.sha256(source.read_bytes()).hexdigest().lower()!=entry["sha256"].lower():
        raise RuntimeError("Asset hash mismatch: "+str(source))
    dest="/Game/AIGolfer/Vegetation/"+role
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
    limit=30000 if role=="pine" else 256
    triangles=unreal.GolfLandscapeLibrary.count_mesh_triangles(mesh,0)
    if triangles<=0 or triangles>limit:
        raise RuntimeError(f"{role} mesh exceeds initial geometry budget ({triangles} > {limit}); optimize before use")
    lod_count=mesh_editor.get_lod_count(mesh)
    if role=="pine" and lod_count<3:
        unreal.log_warning("Pine mesh has fewer than three LODs; configure reduction or authored LODs before performance testing")
    unreal.log(f"{role}: {triangles} triangles at LOD0, {lod_count} LODs")
    # Save only after explicit user action in editor.
    configured[roles[role]]=mesh.get_path_name().split(".")[0]
for key,value in configured.items():
    os.environ[key]=value
    unreal.log(key+"="+value)
unreal.log("Vegetation configured for current editor session; inspect material alpha, normals and LODs before saving.")
