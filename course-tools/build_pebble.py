"""Prepare Pebble Beach nines using ODbL OpenStreetMap data and USGS 3DEP."""
import argparse
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request
import urllib.error
import time

import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import transform, transform_geom
from rasterio.windows import Window, bounds as window_bounds
from shapely.geometry import LineString, Point, box, mapping
from shapely.ops import polygonize, unary_union

from build_augusta import SERVICE, download
from build_back_nine import ATTRIBUTION, attach_routes, bounds_for, write
from build_osm_scenery import OSM_MAP, extract, normalize_map, read_json
from export_dem import export, sha256
from export_play_surface import export as play_surface
from export_smooth_water import build as water_bodies, export as smooth_water, terrain_sampler
from export_unreal import SIZES, build as unreal_export
from surface_map import PALETTE, build as rasterize_surfaces
from validate_unreal_export import validate

OSM_BOUNDS=(-121.960,36.550,-121.918,36.573)
CRS="EPSG:26910"
# Select explicit ways to distinguish the Links from the neighboring Hay.
WAYS=(671717506,697017037,697018630,697017030,697017031,697017032,697017033,697017034,697017035,
      671717503,671717505,697017025,697017026,697017027,697017028,697017029,697848719,671717507)
PARS=(4,5,4,4,3,5,3,4,4,4,4,3,4,5,4,4,3,5)
SCORECARD="https://www.pebblebeach.com/content/uploads/PebbleBeach-Scorecard.pdf"


def nodes(data):
    return {e["id"]:(e["lon"],e["lat"]) for e in data["elements"] if e["type"]=="node"}


def routes(data):
    by_id={e["id"]:e for e in data["elements"] if e["type"]=="way"}
    xy=nodes(data)
    lines=[]
    for number,(way,par) in enumerate(zip(WAYS,PARS),1):
        record=by_id.get(way,{})
        tags=record.get("tags",{})
        if (tags.get("golf"),tags.get("ref"),tags.get("par"))!=("hole",str(number),str(par)):
            raise ValueError(f"Missing or changed Pebble way {way} at No. {number}")
        x,y=transform("EPSG:4326",CRS,*zip(*(xy[i] for i in record["nodes"])))
        dist=float(np.hypot(np.diff(x),np.diff(y)).sum())
        if not 60<=dist<=700:
            raise ValueError(f"Implausible centerline for Pebble No. {number}")
        lines.append(dict(number=number,name="Pebble Beach",par=par,osm_way=way,
                          mapped_centerline_length_m=round(dist,2),projected=list(zip(x,y))))
    return lines


def ocean_polygon(data,frame=OSM_BOUNDS):
    """OSM coastline direction has land on its left and water on its right."""
    region=box(*frame)
    xy=nodes(data)
    shore=[]
    for e in data["elements"]:
        if e["type"]!="way" or e.get("tags",{}).get("natural")!="coastline":
            continue
        coords=[xy[i] for i in e["nodes"]]
        for a,b in zip(coords,coords[1:]):
            if a==b:
                continue
            clipped=LineString((a,b)).intersection(region)
            if clipped.geom_type=="LineString" and clipped.length>0:
                left,right=list(clipped.coords)
                if math.dist(a,left)>math.dist(a,right):
                    clipped=LineString((right,left))
                shore.append(clipped)
    faces=list(polygonize(unary_union([region.boundary,*shore])))
    marked=set()
    for segment in shore:
        a,b=list(segment.coords)
        dx,dy=b[0]-a[0],b[1]-a[1]
        step=min(1e-7,math.hypot(dx,dy)/20)/math.hypot(dx,dy)
        probe=Point((a[0]+b[0])/2+dy*step,(a[1]+b[1])/2-dx*step)
        marked.update(i for i,f in enumerate(faces) if f.contains(probe))
    if not marked or len(marked)==len(faces):
        raise ValueError("OSM coastline could not separate ocean from land")
    return unary_union([faces[i] for i in sorted(marked)])


def terrain(source, target, ocean, bounds, spacing, reuse):
    west,south,east,north=bounds
    width,height=round((east-west)/spacing),round((north-south)/spacing)
    grid=from_origin(west,north,spacing,spacing)
    urls=[]
    parts=[]
    # Use the directly verified front crop when it fits; tile wider crops.
    chunk=900 if max(width,height)<=900 else 600
    for row in range(0,height,chunk):
        for col in range(0,width,chunk):
            win=Window(col,row,min(chunk,width-col),min(chunk,height-row))
            tile_bounds=window_bounds(win,grid)
            q=dict(bbox=",".join(map(str,tile_bounds)),bboxSR=26910,imageSR=26910,
                   size=f"{win.width},{win.height}",format="tiff",pixelType="F32",noData=-9999,
                   renderingRule=json.dumps({"rasterFunction":"None"}),
                   interpolation="RSP_BilinearInterpolation",f="image")
            url=SERVICE+"/exportImage?"+urllib.parse.urlencode(q)
            urls.append(url)
            parts.append((win,tile_bounds,url))
    if not reuse:
        pending=source.with_suffix(".pending.tif")
        try:
            with rasterio.open(pending,"w",driver="GTiff",width=width,height=height,count=1,
                              crs=CRS,transform=grid,dtype="float32",nodata=-9999,compress="deflate") as output:
                for i,(win,expected,url) in enumerate(parts):
                    part=source.with_name(f"usgs-part-{i}.tif")
                    try:
                        for attempt in range(3):
                            try:
                                download(url,part)
                                break
                            except (urllib.error.URLError,TimeoutError) as error:
                                if attempt==2 or (isinstance(error,urllib.error.HTTPError) and error.code<500):
                                    raise
                                time.sleep(2**attempt)
                        with rasterio.open(part) as ds:
                            if (ds.crs is None or ds.crs.to_epsg()!=26910 or ds.count!=1 or
                                    ds.shape!=(win.height,win.width) or
                                    not np.allclose(ds.bounds,expected,rtol=0,atol=.02)):
                                raise ValueError("USGS tile does not match requested Pebble grid")
                            output.write(ds.read(1,masked=True).filled(-9999),1,window=win)
                    finally:
                        part.unlink(missing_ok=True)
            pending.replace(source)
        finally:
            pending.unlink(missing_ok=True)
    with rasterio.open(source) as ds:
        if (ds.crs is None or ds.crs.to_epsg()!=26910 or ds.count!=1 or
                ds.shape!=(height,width) or not np.allclose(ds.bounds,bounds,rtol=0,atol=.02)):
            raise ValueError("DEM does not match the selected nine")
        h=ds.read(1,masked=True)
        offshore=rasterize([(transform_geom("EPSG:4326",CRS,mapping(ocean)),1)],
                          out_shape=h.shape,transform=ds.transform).astype(bool)
        if ((np.ma.getmaskarray(h)|~np.isfinite(h.data)) & ~offshore).any():
            raise ValueError("DEM missing on dry ground; refusing to guess terrain")
        # Coastline is mapped; underwater depth is only a visual placeholder.
        z=np.where(offshore,-5.,h.data).astype("float32")
        if not -50<z.min()<z.max()<300:
            raise ValueError("Unexpected local elevation limits")
        profile=ds.profile
        profile.update(nodata=None,dtype="float32",compress="deflate")
        with rasterio.open(target,"w",**profile) as output:
            output.write(z,1)
    return urls


def localize_holes(lines, m, surface, height):
    """Resolve tee/pin cells against the exported terrain and physics masks."""
    with rasterio.open(surface) as ds:
        rgb=ds.read().transpose(1,2,0)
    w,h=m["surface_extent_cm"]
    sx,sy=w/rgb.shape[1],h/rgb.shape[0]
    ex=m["georeference"]["origin_easting_m"]
    ny=m["georeference"]["origin_northing_m"]
    for rec in lines:
        for index,label in ((0,"tee"),(-1,"green")):
            xe,yn=rec["projected"][index]
            x,y=100*(xe-ex),100*(ny-yn)
            row,col=int((y+h/2)/sy),int((x+w/2)/sx)
            radius=math.ceil(1800/min(sx,sy))
            lo_r,lo_c=max(0,row-radius),max(0,col-radius)
            candidates=np.argwhere(np.all(rgb[lo_r:row+radius+1,lo_c:col+radius+1]==PALETTE[label],axis=2))
            margin=1 if label=="tee" else 3
            for _,r,c in sorted((int(r+lo_r-row)**2+int(c+lo_c-col)**2,int(r)+lo_r,int(c)+lo_c)
                                for r,c in candidates):
                if not margin<=r<rgb.shape[0]-margin or not margin<=c<rgb.shape[1]-margin:
                    continue
                if not np.all(rgb[r-margin:r+margin+1,c-margin:c+margin+1]==PALETTE[label]):
                    continue
                cx,cy=(c+.5)*sx-w/2,(r+.5)*sy-h/2
                if math.hypot(cx-x,cy-y)>1800:
                    continue
                if label=="tee":
                    next_x,next_n=rec["projected"][1]
                    aim=np.array((100*(next_x-ex)-cx,100*(ny-next_n)-cy))
                    if np.linalg.norm(aim)<1.:
                        continue
                    x1,y1=np.array((cx,cy))+100*aim/np.linalg.norm(aim)
                    row1,col1=int((y1+h/2)/sy),int((x1+w/2)/sx)
                    if tuple(rgb[row1,col1])!=PALETTE["tee"]:
                        continue
                else:
                    grade=np.array((height(cx+100,cy)-height(cx-100,cy),
                                    height(cx,cy+100)-height(cx,cy-100)))/200
                    if np.linalg.norm(grade)>.45:
                        continue
                rec["projected"][index]=(ex+cx/100,ny-cy/100)
                break
            else:
                raise ValueError(f"No playable {label} near Pebble No. {rec['number']}")


def prepare(raw,out,side,osm=None,reuse=False):
    raw.mkdir(parents=True,exist_ok=True)
    out.mkdir(parents=True,exist_ok=True)
    # This API host supplies full way nodes; the public map URL is the provenance.
    url=OSM_MAP.replace("api.openstreetmap.org","www.openstreetmap.org")+"?"+urllib.parse.urlencode(
        {"bbox":",".join(map(str,OSM_BOUNDS))})
    if osm is None:
        osm=raw/"osm-raw.json"
        if not osm.is_file():
            data=read_json(urllib.request.Request(url,headers={"User-Agent":"AI Golfer course-bake/0.1"}),100)
            routes(data)
            write(osm,data)
    data=json.loads(osm.read_text())
    lines=routes(data)
    lines=lines[:9] if side=="front" else lines[9:]
    spacing=2.
    bounds=bounds_for(lines,spacing)
    ocean=ocean_polygon(data)
    work=raw/side
    work.mkdir(exist_ok=True)
    dem,land=work/"3dep.tif",work/"terrain.tif"
    dem_urls=terrain(dem,land,ocean,bounds,spacing,reuse)
    course_path=work/"course.json"
    course=export([land],course_path,name=f"Pebble Beach {side} nine",
                  vertical_datum="USGS 3DEP service (no local datum survey)",spacing=spacing,bounds=bounds)
    features,_,skipped=extract(normalize_map(data)["elements"])
    ocean_feature={"type":"Feature","properties":{"surface":"water","name":"Pacific Ocean"},
                   "geometry":mapping(ocean)}
    features["features"].append(ocean_feature)
    feature_path=work/"features.geojson"
    write(feature_path,features)
    surface=work/"surface.png"
    counts=rasterize_surfaces(course_path,feature_path,surface,spacing=.5)
    if not all(counts[k] for k in ("tee","green","fairway","bunker","water")):
        raise ValueError(f"Missing required playing surfaces: {counts}")
    scenery=work/"scenery.json"
    write(scenery,dict(schema_version=1,attribution=ATTRIBUTION,trees=[]))
    # The back-nine crop is slightly wider than 1009 source samples. Pick
    # the smallest legal Landscape that doesn't downsample either axis.
    size=next(size for size in SIZES if size>=max(course["width"],course["depth"]))
    m=unreal_export(course_path,out,size,surface,scenery,terrain_interpolation="monotone-cubic",raster_water=False)
    sample=terrain_sampler(m,(out/m["heightmap_raw"]).read_bytes())
    localize_holes(lines,m,surface,sample)
    attach_routes(m,lines,sample,side)
    m.update(course_id=f"pebble-{side}-nine",course_name="Pebble Beach",
             source_provenance={"osm_url":url,"osm_sha256":sha256(osm),"dem_urls":dem_urls,
                                "dem_sha256":sha256(dem),"scorecard":SCORECARD},
             ocean_note="Mapped OSM shore. Offshore depth is a visual placeholder, not surveyed bathymetry.")
    manifest=out/"landscape.json"
    write(manifest,m)
    play_surface(manifest)
    coast={"type":"FeatureCollection","features":[ocean_feature]}
    coast_path=work/"ocean.geojson"
    write(coast_path,coast)
    level=-100*course["georeference"]["origin_elevation_m"]
    coast_bundle=smooth_water(manifest,coast_path,levels={b["id"]:level for b in water_bodies(m,coast,sample)})
    bodies=coast_bundle["bodies"]
    if not bodies or not any(body["visible_center_fraction"]>.85 for body in bodies):
        (out/"water-smooth-install.json").unlink(missing_ok=True)
        raise ValueError("Pacific export is empty or buried under terrain")
    stats=validate(manifest)
    stats["water_bodies"]=len(bodies)
    print(f"Pebble {side}: {stats}; incomplete OSM elements {skipped}")
    return m


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--nine",choices=("front","back"),required=True)
    p.add_argument("--raw-dir",type=Path,default=Path("data/pebble"))
    p.add_argument("--output-dir",type=Path)
    p.add_argument("--osm-json",type=Path)
    p.add_argument("--reuse-dem",action="store_true")
    a=p.parse_args()
    prepare(a.raw_dir,a.output_dir or Path(f"data/unreal/pebble-{a.nine}-nine"),a.nine,a.osm_json,a.reuse_dem)
