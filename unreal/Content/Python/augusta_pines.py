"""Import the three versioned, project-owned Augusta pine meshes."""
import os
from pathlib import Path
import runpy
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
FORMS=("column","ridge","fan")
REVISIONS=tuple("augusta_pine_v1_"+form for form in FORMS)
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
    try:
        os.environ["AIGOLFER_VEGETATION_ROLES"]="pine"
        os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
        for form in FORMS:
            os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(ROOT/"data/vegetation/augusta-pines-v1"/(form+".json"))
            os.environ.pop("AIGOLFER_TREE_MESH", None)
            runpy.run_path(str(IMPORTER),run_name="__main__")
            mesh=unreal.EditorAssetLibrary.load_asset(os.environ["AIGOLFER_TREE_MESH"])
            if not isinstance(mesh,unreal.StaticMesh) or not is_new_pine(mesh):
                raise RuntimeError("The generated Augusta pine did not import: "+form)
            meshes.append(mesh)
    finally:
        for key,value in prior.items():
            if value is None: os.environ.pop(key,None)
            else: os.environ[key]=value
    return meshes
