"""Run against a selected or explicitly supplied Landscape. No asset download."""
import hashlib
import json
import os
from pathlib import Path
import unreal

ROLE_ENV={"pine":"AIGOLFER_TREE_MESH","broadleaf":"AIGOLFER_BROADLEAF_MESH",
          "azalea_pink":"AIGOLFER_AZALEA_PINK_MESH","azalea_white":"AIGOLFER_AZALEA_WHITE_MESH",
          "azalea_magenta":"AIGOLFER_AZALEA_MAGENTA_MESH"}

def place_vegetation(landscape,manifest_path,allowed_roles=None):
    path=Path(manifest_path)
    m=json.loads(path.read_text())
    center,extent=landscape.get_actor_bounds(False)
    expected=m["extent_cm"]
    if abs(2*extent.x-expected[0])>max(200,expected[0]*.01) or abs(2*extent.y-expected[1])>max(200,expected[1]*.01):
        raise RuntimeError("Landscape bounds do not match manifest")
    origin_z=landscape.get_actor_location().z
    records=[]
    if m.get("trees"):
        records.extend(json.loads((path.parent/m["trees"]).read_text()))
    override=os.environ.get("AIGOLFER_PLANTING_OVERRIDE")
    if override:
        bundle=json.loads(Path(override).read_text())
        if (bundle.get("schema_version")!=1 or bundle.get("revision")!="bloom_v2"
                or bundle.get("manifest_sha256")!=hashlib.sha256(path.read_bytes()).hexdigest()
                or bundle.get("heightfield_sha256")!=hashlib.sha256((path.parent/m["heightmap_raw"]).read_bytes()).hexdigest()):
            raise RuntimeError("Revised garden placement does not match this landscape")
        records.extend(bundle["plants"])
    elif m.get("planting"):
        records.extend(json.loads((path.parent/m["planting"]).read_text()))
    groups={}
    require_flowers=os.environ.get("AIGOLFER_REQUIRE_FLOWERS")=="1"
    if require_flowers and not any(t.get("role","").startswith("azalea_") for t in records):
        raise RuntimeError("No azalea placements in the prepared export")
    for t in records:
        role=t.get("role","pine")
        if role not in ROLE_ENV:
            raise RuntimeError("Unknown vegetation role: "+role)
        if allowed_roles is not None and role not in allowed_roles:
            continue
        asset=os.environ.get(ROLE_ENV[role])
        if not asset and role=="broadleaf":
            asset=os.environ.get(ROLE_ENV["pine"])
        if not asset:
            groups.setdefault(("missing",role),[]).append(t)
            continue
        groups.setdefault((asset,role),[]).append(t)
    for (asset,role),items in groups.items():
        if asset=="missing":
            if require_flowers and role.startswith("azalea_"):
                raise RuntimeError("Missing required flowering shrub asset: "+role)
            unreal.log_warning(f"No asset for {role}; skipping {len(items)} placements")
            continue
        mesh=unreal.EditorAssetLibrary.load_asset(asset)
        if not isinstance(mesh,unreal.StaticMesh):
            raise RuntimeError("Invalid vegetation asset "+asset)
        locations=[unreal.Vector(t["location_cm"][0]+center.x,t["location_cm"][1]+center.y,t["location_cm"][2]+origin_z) for t in items]
        heights=[float(t["height_cm"]) for t in items]
        # Shrubs are visible across the hole from the tee, so do not cull at grass distances.
        cull=38000.0 if role.startswith("azalea") else 65000.0
        if not unreal.GolfLandscapeLibrary.place_trees(mesh,locations,heights,"AI Golfer - "+role,cull):
            raise RuntimeError("Vegetation placement failed for "+role+"; check duplicate actor labels")
        unreal.log(f"Placed {len(items)} {role} instances")

if __name__=="__main__":
    actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    selected=[a for a in actors.get_selected_level_actors() if isinstance(a,unreal.Landscape)]
    if len(selected)!=1:
        raise RuntimeError("Select exactly one Landscape")
    root=Path(unreal.Paths.project_dir()).resolve().parent
    path=Path(os.environ.get("AIGOLFER_LANDSCAPE_MANIFEST",str(root/"data/unreal/hole12/landscape.json")))
    place_vegetation(selected[0],path)
