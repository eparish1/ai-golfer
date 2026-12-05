"""Preserve original mapped water outlines without refining the elevation grid."""
import math
import numpy as np
from rasterio.features import rasterize
from rasterio.transform import from_bounds
from rasterio.warp import transform_geom


def refine_mask(course,features,spacing=.5):
    if not .25<=spacing<=1.0:
        raise ValueError("Water raster spacing must be .25 to 1 m")
    g=course["georeference"]
    w,h=course["width"]*course["spacing_m"],course["depth"]*course["spacing_m"]
    cols,rows=math.ceil(w/spacing),math.ceil(h/spacing)
    if min(cols,rows)<2 or rows*cols>12_000_000:
        raise ValueError("Refined shoreline raster exceeds memory budget")
    x,y=g["origin_easting_m"],g["origin_northing_m"]
    shapes=[]
    for f in features["features"]:
        if f.get("properties",{}).get("surface")!="water":
            continue
        geometry=f["geometry"]
        if geometry["type"] not in ("Polygon","MultiPolygon"):
            raise ValueError("Mapped water must contain polygons")
        shapes.append((transform_geom("EPSG:4326",g["crs_wkt"],geometry),1))
    if not shapes:
        raise ValueError("No water polygons available for shoreline refinement")
    mask=rasterize(shapes,out_shape=(rows,cols),
        transform=from_bounds(x-w/2,y-h/2,x+w/2,y+h/2,cols,rows),
        fill=0,dtype="uint8").astype(bool)
    if not mask.any():
        raise ValueError("Mapped water polygons do not intersect terrain")
    return mask
