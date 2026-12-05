"""Camellia (No. 10): reference-guided planting and playable viewpoints."""
import math
import numpy as np
from shapely.geometry import Point, shape
from rasterio.warp import transform_geom

from build_azalea_meshes import CAMELLIA_ROLE
from surface_map import PALETTE

REFERENCE = "https://shop.masters.com/details.aspx?cat=24&pn=MSTRI092"
SOFT_MARGIN = {PALETTE['rough'], PALETTE['woodland']}


def unit(vector):
    length = np.linalg.norm(vector)
    if length < 1.:
        raise ValueError("No. 10 approach has no direction")
    return vector/length


def place_camellias(green, forward, classify, sample, clear_of_trees):
    """Three asymmetric pockets on safe rough or woodland, not a hedge."""
    green, forward = np.asarray(green), np.asarray(forward)
    right = np.array([-forward[1], forward[0]])
    rng = np.random.default_rng(510)
    accepted = []
    for along, side in ((18, -16), (26, 6), (5, 21)):
        anchor = green + 100*(along*forward + side*right)
        for _ in range(68):
            offset = rng.normal(0, [360., 280.])
            x,y = at = anchor + offset[0]*forward + offset[1]*right
            if np.linalg.norm(offset)>715. or not clear_of_trees(at):
                continue
            if any(np.linalg.norm(at-p[:2])<185. for p in accepted):
                continue
            # Keep canopy clear of the playable surface and water in all directions.
            probe = [at, *(at + 150*np.array([np.cos(i), np.sin(i)])
                           for i in np.arange(8)*np.pi/4)]
            if any(classify(*p) not in SOFT_MARGIN for p in probe):
                continue
            accepted.append([float(x),float(y),sample(x,y)])
    return [{"role":CAMELLIA_ROLE,"location_cm":p,
             "height_cm":round(float(rng.uniform(115.,205.)),1),
             "source":"camellia_reference_guided"} for p in accepted]


def camellia_pass(manifest, hole, rgb, features, sample, trees):
    route=np.array(hole["centerline_cm"],float)
    tee,green=route[[0,-1],:2]
    # Use a look-back distance rather than a potentially very short final OSM segment.
    k=next(i for i in range(len(route)-2,-1,-1) if np.linalg.norm(green-route[i,:2])>1000.)
    forward=unit(green-route[k,:2])
    right=np.array([-forward[1],forward[0]])
    w,h=manifest["surface_extent_cm"]
    nr,nc=rgb.shape[:2]
    def classify(x,y):
        row,col=int((y/h+.5)*nr),int((x/w+.5)*nc)
        if .0 <= x/w+.5 < 1. and .0 <= y/h+.5 < 1.:
            return tuple(rgb[row,col])
        return None
    trunks=np.array([t["location_cm"][:2] for t in trees],dtype=float).reshape(-1,2)
    trunks=trunks[np.sum((trunks-green)**2,axis=1)<7000.**2]
    shrubs=place_camellias(green,forward,classify,sample,
        lambda p: np.all(np.sum((trunks-p)**2,axis=1)>95.**2))
    geo=manifest["georeference"]
    def to_world(p):
        return 100*np.array([p.x-geo["origin_easting_m"],geo["origin_northing_m"]-p.y])
    candidates=[]
    for f in features["features"]:
        if f["properties"]["surface"]!="bunker":
            continue
        poly=shape(transform_geom("EPSG:4326",geo["crs_wkt"],f["geometry"]))
        aim=to_world(poly.representative_point())
        longitudinal=float((green-aim)@forward)
        lateral=float(abs((aim-green)@right))
        if 3800.<longitudinal<15500. and lateral<4900. and poly.area>170.:
            candidates.append((poly.area,aim))
    bunker=max(candidates,key=lambda p:p[0])[1] if candidates else None
    def view(name, p, look, height, fov):
        x,y=p
        elevation=sample(x,y)+height
        return {"name":"No. 10 "+name,"location_cm":[float(x),float(y),float(elevation)],
                "yaw_deg":math.degrees(math.atan2(look[1]-y,look[0]-x)),
                "pitch_deg":math.degrees(math.atan2(sample(*look)+95-elevation,np.linalg.norm(look-p))),
                "horizontal_fov_deg":fov}
    views=[view("Camellia tee",tee,route[1,:2],167,72)]
    if bunker is not None:
        # Raised bank-side view to reveal the hazard's mapped shape, not a playing position.
        views.append(view("MacKenzie bunker",bunker-forward*2500+right*1900,bunker,840,65))
    views.append(view("green plateau",green+forward*1600+right*1100,green,575,66))
    return shrubs,views,{
        "name":"Camellia","reference":REFERENCE,
        "tee_to_green_drop_m":round((sample(*tee)-sample(*green))/100,2),
        "tee_to_mackenzie_bunker_drop_m":None if bunker is None else
            round((sample(*tee)-sample(*bunker))/100,2),
        "camellia_instances":len(shrubs),
        "mackenzie_bunker_center_cm":None if bunker is None else bunker.tolist(),
        "planting_provenance":"Reference-guided grouping; not surveyed plant locations.",
        "terrain_changed":False,
    }


def export_detail(manifest_path, features_path):
    """Emit an additive, heightfield-bound patch beside an existing export."""
    import hashlib
    import json
    from pathlib import Path
    import rasterio
    from build_azalea_meshes import camellia_asset
    from export_smooth_water import terrain_sampler

    manifest_path=Path(manifest_path)
    root=manifest_path.parent
    m=json.loads(manifest_path.read_text())
    if m.get("course_id")!="augusta-back-nine":
        raise ValueError("Camellia detail requires an Augusta back-nine export")
    h=next(h for h in m["holes"] if h["number"]==10)
    raw=(root/m["heightmap_raw"]).read_bytes()
    with rasterio.open(root/m["surface_texture"]) as f:
        rgb=f.read().transpose(1,2,0)
    shrubs,views,report=camellia_pass(m,h,rgb,json.loads(Path(features_path).read_text()),
        terrain_sampler(m,raw),json.loads((root/m["trees"]).read_text()))
    if not shrubs or len(views)!=3:
        raise ValueError("No. 10 source data is missing recognizable play features")
    assets=root/"camellia"
    assets.mkdir(exist_ok=True)
    (assets/"assets.json").write_text(json.dumps({"schema_version":1,
        "assets":[camellia_asset(assets)]},indent=2)+"\n")
    record={"schema_version":1, "revision":"camellia_v1",
            "layout_sha256":hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
            "height_sha256":hashlib.sha256(raw).hexdigest(),
            "plants":shrubs, "views":views, "reference":report}
    target=root/"camellia-detail.json"
    tmp=target.with_suffix(".tmp")
    tmp.write_text(json.dumps(record,indent=2,allow_nan=False)+"\n")
    tmp.replace(target)
    return report


if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest", type=Path)
    p.add_argument("features", type=Path)
    args=p.parse_args()
    print(export_detail(args.manifest,args.features))
