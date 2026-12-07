"""Import textured Augusta pines with per-mesh reduced LODs."""
import os
from pathlib import Path
import runpy
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
FORMS=("column","ridge","fan")
REVISIONS=tuple("augusta_pine_v2_stable_"+form for form in FORMS)
IMPORTER=Path(__file__).with_name("import_vegetation.py")
PREFIX="AI Golfer - native "
STAGED="AI Golfer - staged Augusta pine "


def is_new_pine(mesh):
    return any(f"/pine/{revision}/" in mesh.get_path_name() for revision in REVISIONS)


def import_meshes():
    keys=("AIGOLFER_VEGETATION_MANIFEST","AIGOLFER_VEGETATION_ROLES",
          "AIGOLFER_SKIP_GENERATED_TURF","AIGOLFER_TREE_MESH")
    prior={key:os.environ.get(key) for key in keys}
    meshes=[]
    library=unreal.EditorAssetLibrary
    count=unreal.GolfLandscapeLibrary.count_mesh_triangles
    try:
        os.environ["AIGOLFER_VEGETATION_ROLES"]="pine"
        os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
        for form,revision in zip(FORMS,REVISIONS):
            # Let the normal importer reduce each mesh's own source geometry.
            # Do not splice another mesh description into its LODs: the native
            # editor can terminate in that code path, before Python can catch it.
            os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(ROOT/"data/vegetation/augusta-pines-v2"/(form+".json"))
            os.environ.pop("AIGOLFER_TREE_MESH",None)
            note="Import or reduce textured pine: "+form
            stage=os.environ.get("AIGOLFER_PINE_UPDATE_STAGE")
            if stage:
                Path(stage).write_text(note+"\n")
            unreal.log(note)
            runpy.run_path(str(IMPORTER),run_name="__main__")
            mesh=library.load_asset(os.environ["AIGOLFER_TREE_MESH"])
            if not isinstance(mesh,unreal.StaticMesh) or f"/pine/{revision}/" not in mesh.get_path_name():
                raise RuntimeError("The Augusta pine did not import: "+form)
            triangles=[count(mesh,i) for i in range(3)]
            if not (0<triangles[2]<triangles[1]<triangles[0]<=3600
                    and triangles[2]>=.25*triangles[0]):
                raise RuntimeError(f"Pine reduction failed for {form}: {triangles}")
            if not library.save_loaded_asset(mesh,only_if_is_dirty=True):
                raise RuntimeError("Cannot save pine "+form)
            unreal.log(f"Pine {form}: camera LOD triangle counts {triangles}")
            meshes.append(mesh)
    finally:
        for key,value in prior.items():
            if value is None: os.environ.pop(key,None)
            else: os.environ[key]=value
    return meshes
