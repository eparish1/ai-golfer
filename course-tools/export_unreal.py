"""Convert existing course JSON into UE Landscape files, centimeters and placement data.

Rows run north to south. Unreal X=east, Y=south, Z=up. No vertical exaggeration.
The imported landscape must be centered at world XY=0 and have actor Z=0,
or placement data must be translated by the actual landscape center.
"""
import argparse
import json
import math
from pathlib import Path
import struct
import zlib

import numpy as np
import rasterio
from surface_map import PALETTE
from terrain_interpolation import monotone_resample
from water_geometry import build_water
from refine_water_mask import refine_mask
from shoreline_detail import detail_masks
from solar_lighting import build_lighting
from bridge_geometry import build_bridge
from hole12_landscape_design import bunker_relief, planting, tree_role

SIZES = (253, 505, 1009, 2017)


def png_gray(path, data):
    """Write exact 8/16-bit grayscale PNG without color profiles or gamma."""
    a = np.asarray(data)
    if a.ndim != 2 or a.dtype not in (np.dtype("uint8"), np.dtype("uint16")):
        raise ValueError("Expected 8/16-bit unsigned grayscale grid")
    bits = a.dtype.itemsize * 8
    a = a.astype(">u2", copy=False) if bits == 16 else a
    raw = b"".join(b"\x00" + row.tobytes() for row in a)
    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xffffffff))
    header = struct.pack(">IIBBBBB", a.shape[1], a.shape[0], bits, 0, 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
                     + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def resample(grid, n):
    """Bilinear resampling preserves the source grid's endpoint coordinates."""
    rows, cols = grid.shape
    x = np.linspace(0, cols-1, n)
    y = np.linspace(0, rows-1, n)
    xx = np.arange(cols)
    intermediate = np.stack([np.interp(x, xx, row) for row in grid])
    return np.stack([np.interp(y, np.arange(rows), col) for col in intermediate.T], axis=1)


def height_at(grid, x, y, spacing):
    rows, cols = grid.shape
    gx, gy = x/spacing+(cols-1)/2, y/spacing+(rows-1)/2
    if not (-1e-8 <= gx <= cols-1+1e-8 and -1e-8 <= gy <= rows-1+1e-8):
        raise ValueError("Viewpoint outside terrain")
    # Avoid roundoff failures at an exactly clipped raster edge.
    gx,gy=min(cols-1,max(0.,gx)),min(rows-1,max(0.,gy))
    ix, iy = min(int(gx),cols-2), min(int(gy),rows-2)
    u,v = gx-ix,gy-iy
    return float((1-v)*((1-u)*grid[iy,ix]+u*grid[iy,ix+1])
                 +v*((1-u)*grid[iy+1,ix]+u*grid[iy+1,ix+1]))


def build(course_path, out, size=505, surface=None, scenery=None, viewpoint=None, water_levels=None, art_direction=False, bunker_depth=0.0, bridge_config=None, solar_time=None, water_features=None, water_spacing=.5, terrain_interpolation="bilinear", raster_water=True):
    course = json.loads(Path(course_path).read_text())
    if course.get("schema_version") != 1 or size not in SIZES:
        raise ValueError("Unsupported course schema or landscape dimensions")
    cols, rows, spacing = course["width"], course["depth"], float(course["spacing_m"])
    if min(cols,rows)<2 or not math.isfinite(spacing) or spacing<=0:
        raise ValueError("Invalid source grid")
    grid = np.asarray(course["heights_m"], dtype=np.float64).reshape(rows,cols)
    if not np.isfinite(grid).all():
        raise ValueError("Nonfinite elevations")
    x_extent, y_extent = (cols-1)*spacing,(rows-1)*spacing
    if terrain_interpolation == "monotone-cubic":
        sampled = monotone_resample(grid, size)
    elif terrain_interpolation == "bilinear":
        sampled = resample(grid, size)
    else:
        raise ValueError(f"Unsupported terrain interpolation: {terrain_interpolation}")
    rgb = None
    relief = np.zeros_like(sampled)
    if surface:
        with rasterio.open(surface) as ds:
            if ds.count!=3:
                raise ValueError("Expected RGB course surface PNG")
            rgb=ds.read().transpose(1,2,0)
        u=(np.linspace(0,cols-1,size)+.5)/cols
        v=(np.linspace(0,rows-1,size)+.5)/rows
        image=rgb[np.minimum((v*rgb.shape[0]).astype(int),rgb.shape[0]-1)[:,None],
                  np.minimum((u*rgb.shape[1]).astype(int),rgb.shape[1]-1)[None,:]]
        if bunker_depth:
            if spacing<2.5:
                raise ValueError("Artistic bunker relief is restricted to coarse DEMs (>=2.5 m spacing)")
            relief=bunker_relief(rgb,image,x_extent/(size-1),y_extent/(size-1),bunker_depth)
            sampled+=relief
    elif bunker_depth or art_direction:
        raise ValueError("Art direction requires mapped surface image")
    # UE landscape: local height cm = (uint16 - 32768) * ZScale / 128.
    # Pick a symmetric range about the course reference datum, with 5% headroom.
    zscale = max(1.0, math.ceil(float(np.abs(sampled).max())*100/255.0*1.05))
    encoded = np.rint(sampled*100*128/zscale+32768)
    if np.any((encoded<0)|(encoded>65535)):
        raise ValueError("Height encoding overflow")
    out = Path(out)
    out.mkdir(parents=True,exist_ok=True)
    png_gray(out/"height.png",encoded.astype(np.uint16))
    (out/"height.r16").write_bytes(encoded.astype("<u2").tobytes())
    layers = {}
    surface_texture = None
    material_masks = {}
    water_info = None
    if water_features and water_levels:
        raise ValueError('Water level IDs depend on raster resolution; regenerate without overrides or use the original raster')
    if surface:
        # Surface image spans pixel edges; landscape spans the pixel centers.
        # Preserve the full surface map pixel resolution, including boundaries finer than terrain.
        surface_texture = "surface.png"
        import shutil
        if Path(surface).resolve() != (out/surface_texture).resolve():
            shutil.copyfile(surface,out/surface_texture)
        # Full-resolution linear masks; each RGB channel represents one class.
        # Do not resample these to the coarser landscape height grid.
        for filename, names in (("mask_non_turf.png", ("bunker","woodland","water")),
                                ("mask_turf.png", ("fairway","green","path"))):
            channels = np.stack([np.all(rgb==PALETTE[name],axis=2) for name in names]).astype(np.uint8)*255
            with rasterio.open(out/filename,"w",driver="PNG",width=rgb.shape[1],height=rgb.shape[0],count=3,dtype="uint8") as ds:
                ds.write(channels)
            material_masks[filename] = list(names)
        detail=detail_masks(rgb,(cols*spacing,rows*spacing))
        with rasterio.open(out/"mask_detail.png","w",driver="PNG",width=rgb.shape[1],height=rgb.shape[0],count=3,dtype="uint8") as ds:
            ds.write(detail)
        material_masks["mask_detail.png"]=["wet_bank","green_collar","bunker_lip"]
        # Sample the same quantized, resampled surface used by Unreal.
        decoded=(encoded-32768)*zscale/128/100
        def terrain_cm(x,y):
            return 100*height_at(decoded,x/100*(size-1)*spacing/x_extent,
                                 y/100*(size-1)*spacing/y_extent,spacing)
        if raster_water:
            water_mask=np.all(rgb==PALETTE["water"],axis=2)
            if water_features:
                water_mask=refine_mask(course,json.loads(Path(water_features).read_text()),water_spacing)
            water_info=build_water(water_mask,
                (100*cols*spacing,100*rows*spacing),(100*x_extent,100*y_extent),
                terrain_cm,overrides=water_levels,merge_runs=bool(water_features))
            if water_levels:
                missing=set(water_levels)-{b["id"] for b in water_info["bodies"]}
                if missing:
                    raise ValueError("Water level overrides refer to unknown body IDs: "+str(sorted(missing)))
            water_info['shoreline_source']='mapped polygons' if water_features else 'classified surface raster'
            water_info['pixel_spacing_m']=[cols*spacing/water_mask.shape[1],rows*spacing/water_mask.shape[0]]
        else:
            # Large coastal water is exported separately as a clipped polygon.
            water_info={"schema_version":1,"bodies":[],"shoreline_source":"external polygon mesh"}
        (out/"water.json").write_text(json.dumps(water_info,separators=(",",":")))
        classified = np.zeros((size,size),dtype=bool)
        for name,color in PALETTE.items():
            mask = np.all(image==color,axis=2)
            classified |= mask
            png_gray(out/f"layer_{name}.png",mask.astype(np.uint8)*255)
            layers[name]=f"layer_{name}.png"
        if not classified.all():
            raise ValueError("Surface map contains unknown palette colors")
    placement = {"schema_version":1,"units":"cm","axes":"+X east, +Y south, +Z up",
                 "heightmap":"height.png","heightmap_raw":"height.r16","size":size,
                 "scale":[100*x_extent/(size-1),100*y_extent/(size-1),zscale],
                 "extent_cm":[100*x_extent,100*y_extent],
                 "surface_texture":surface_texture,
                 "material_masks":material_masks,
                 "water":"water.json" if water_info is not None else None,
                 "water_shoreline_source":water_info.get("shoreline_source") if water_info else None,
                 "water_pixel_spacing_m":water_info.get("pixel_spacing_m") if water_info else None,
                 "water_bodies":[{k:v for k,v in b.items() if k not in ("vertices_cm","triangles")} for b in water_info["bodies"]] if water_info else [],
                 "surface_extent_cm":[100*cols*spacing,100*rows*spacing],
                 "source_spacing_m":spacing, "terrain_interpolation":terrain_interpolation,
                 "art_direction":{"enabled":art_direction,"bunker_relief_requested_m":bunker_depth,
                                  "max_applied_depth_m":float(-relief.min()),
                                  "note":"Optional visual estimate; original DEM unchanged"},
                 "height_quantization_cm":zscale/128,
                 "georeference":course["georeference"],"layers":layers}
    if solar_time:
        placement["lighting"]=build_lighting(course["georeference"],solar_time)
    def local_height(x,y):
        return height_at(sampled,x*(size-1)*spacing/x_extent,y*(size-1)*spacing/y_extent,spacing)
    if bridge_config:
        bridge=build_bridge(bridge_config,course["georeference"],local_height)
        (out/"bridge.json").write_text(json.dumps(bridge,separators=(",",":")))
        placement["bridge"]="bridge.json"
        placement["bridge_source"]=bridge["source"]
    if viewpoint:
        v=json.loads(Path(viewpoint).read_text())
        x,y=float(v["x"]),float(v["z"])
        yaw=math.degrees(math.atan2(v["target_z"]-y,v["target_x"]-x))
        placement["player_start"]={"location_cm":[100*x,100*y,100*local_height(x,y)+110],
                                   "yaw_deg":yaw,"name":v.get("name","Tee")}
        gx,gy=float(v["target_x"]),float(v["target_z"])
        def camera(label,px,py,height,tx,ty,target_height,fov):
            pz=100*local_height(px,py)+height
            tz=100*local_height(tx,ty)+target_height
            return {"name":label,"location_cm":[100*px,100*py,pz],
                    "yaw_deg":math.degrees(math.atan2(ty-py,tx-px)),
                    "pitch_deg":math.degrees(math.atan2(tz-pz,100*math.hypot(tx-px,ty-py))),
                    "horizontal_fov_deg":fov}
        placement["reference_cameras"]=[
            camera("Tee eye level",x,y,165,gx,gy,60,65),
            camera("Green looking back",gx,gy,165,x,y,60,65),
            camera("Elevated tee overview",x,y,2400,gx,gy,0,75)]
    if art_direction:
        if not viewpoint:
            raise ValueError("Art direction requires tee and green viewpoint")
        plants=planting(rgb,(cols*spacing,rows*spacing),v,local_height)
        (out/"planting.json").write_text(json.dumps(plants,separators=(",",":")))
        placement["planting"]="planting.json"
        placement["art_direction"]["shrub_count"]=len(plants)
    if scenery:
        data=json.loads(Path(scenery).read_text())
        trees=[]
        for t in data["trees"]:
            x,y=t["x"],t["z"]
            role=tree_role(x,y,t["source"]) if art_direction else "pine"
            height=float(t["height"])
            if art_direction and t["source"]=="procedural_woodland":
                height *= 1.5 if role=="pine" else 1.1
            if art_direction and t["source"]=="procedural_woodland" and any(
                (100*x-p["location_cm"][0])**2+(100*y-p["location_cm"][1])**2 < 240**2 for p in plants):
                continue
            trees.append({"location_cm":[100*x,100*y,100*local_height(x,y)],
                          "height_cm":100*height,"source":t["source"],"role":role})
        (out/"trees.json").write_text(json.dumps(trees,separators=(",",":")))
        placement["trees"]="trees.json"
        placement["attribution"]=data.get("attribution","")
    (out/"landscape.json").write_text(json.dumps(placement,indent=2)+"\n")
    print(json.dumps({k:v for k,v in placement.items() if k!="georeference"},indent=2))
    return placement


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--course",type=Path,required=True)
    p.add_argument("--output-dir",type=Path,required=True)
    p.add_argument("--size",type=int,choices=SIZES,default=505)
    p.add_argument("--surface",type=Path)
    p.add_argument("--scenery",type=Path)
    p.add_argument("--viewpoint",type=Path)
    p.add_argument("--water-levels",type=Path,help="JSON mapping water body IDs to local elevation in cm")
    p.add_argument("--art-direction",action="store_true",help="Reference-guided planting and estimated forest composition")
    p.add_argument("--bunker-depth",type=float,default=0.0,help="Optional artistic basin depth (meters), coarse DEM only")
    p.add_argument("--bridge-config",type=Path,help="Verified WGS84 bridge endpoints and visual dimensions")
    p.add_argument("--solar-time",help="ISO timestamp with UTC offset for daylight direction")
    p.add_argument("--water-features",type=Path,help="Original mapped GeoJSON for submeter shorelines")
    p.add_argument("--water-spacing",type=float,default=.5)
    a=p.parse_args()
    levels=json.loads(a.water_levels.read_text()) if a.water_levels else None
    build(a.course,a.output_dir,a.size,a.surface,a.scenery,a.viewpoint,levels,a.art_direction,a.bunker_depth,json.loads(a.bridge_config.read_text()) if a.bridge_config else None,a.solar_time,a.water_features,a.water_spacing)


if __name__=="__main__":
    main()
