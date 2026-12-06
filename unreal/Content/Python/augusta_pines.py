"""Import textured Augusta pines with a cheaper opaque far LOD."""
import os
from pathlib import Path
import runpy
import unreal

ROOT=Path(unreal.Paths.project_dir()).resolve().parent
FORMS=("column","ridge","fan")
REVISIONS=tuple("augusta_pine_v2_"+form for form in FORMS)
LOD_SIZES=[1.,.22,.085]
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
    editor=unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
    count=unreal.GolfLandscapeLibrary.count_mesh_triangles
    def load(form,far=False):
        key="far_"+form if far else form
        os.environ["AIGOLFER_VEGETATION_MANIFEST"]=str(ROOT/"data/vegetation/augusta-pines-v2"/(key+".json"))
        os.environ.pop("AIGOLFER_TREE_MESH",None)
        runpy.run_path(str(IMPORTER),run_name="__main__")
        mesh=library.load_asset(os.environ["AIGOLFER_TREE_MESH"])
        revision=("augusta_pine_far_v2_" if far else "augusta_pine_v2_")+form
        if not isinstance(mesh,unreal.StaticMesh) or f"/pine/{revision}/" not in mesh.get_path_name():
            raise RuntimeError("The Augusta pine did not import: "+key)
        return mesh
    try:
        os.environ["AIGOLFER_VEGETATION_ROLES"]="pine"
        os.environ["AIGOLFER_SKIP_GENERATED_TURF"]="1"
        for form in FORMS:
            mesh=load(form)
            if library.get_metadata_tag(mesh,"AIGolferOpaqueFarLOD")!="v2" or not 0<count(mesh,2)<=400:
                proxy=load(form,far=True)
                # LOD0 of the authored proxy has a real mesh description. Copy
                # it into LOD2, reusing a matching opaque slot on repeat runs.
                if editor.set_lod_from_static_mesh(mesh,2,proxy,0,True)!=2:
                    raise RuntimeError("Could not attach opaque far LOD to "+form)
                if not editor.set_lod_screen_sizes(mesh,LOD_SIZES):
                    raise RuntimeError("Could not configure pine screen thresholds")
                if not 0<count(mesh,2)<=400:
                    raise RuntimeError("Opaque far pine exceeded its triangle budget")
                material=proxy.get_material(0)
                if not material or not library.save_loaded_asset(material,only_if_is_dirty=True):
                    raise RuntimeError("Could not save far pine material")
                library.set_metadata_tag(mesh,"AIGolferOpaqueFarLOD","v2")
            if not library.save_loaded_asset(mesh,only_if_is_dirty=True):
                raise RuntimeError("Could not save pine "+form)
            unreal.log(f"Pine {form}: camera LOD triangle counts "+str([count(mesh,i) for i in range(3)]))
            meshes.append(mesh)
    finally:
        for key,value in prior.items():
            if value is None: os.environ.pop(key,None)
            else: os.environ[key]=value
    return meshes
