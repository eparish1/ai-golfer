"""Produce bounded water meshes in centered Unreal centimeters.

A DEM is not bathymetry. Estimate a constant level for each connected mapped
water body, expose explicit level overrides, and report likely buried coverage.
No terrain is modified. Raster edges are limited to the playable terrain.
"""
from collections import deque
import numpy as np


def components(mask):
    remaining = set(map(tuple, np.argwhere(mask)))
    for start in sorted(remaining):
        if start not in remaining:
            continue
        remaining.remove(start)
        queue = deque([start])
        cells = [start]
        while queue:
            r,c = queue.popleft()
            for neighbor in ((r-1,c),(r+1,c),(r,c-1),(r,c+1)):
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    queue.append(neighbor)
                    cells.append(neighbor)
        yield sorted(cells)


def build_water(mask, surface_extent_cm, terrain_extent_cm, terrain_height_cm,
                overrides=None, min_pixels=4, merge_runs=False):
    """terrain_height_cm(x,y) samples the imported landscape surface in cm."""
    mask = np.asarray(mask,dtype=bool)
    if mask.ndim != 2 or min(mask.shape)<2 or int(mask.sum())>200000:
        raise ValueError("Invalid or oversized mapped water mask")
    overrides = overrides or {}
    rows,cols=mask.shape
    w,h=surface_extent_cm
    tx,ty=terrain_extent_cm
    dx,dy=w/cols,h/rows
    bodies=[]
    for cells in components(mask):
        if len(cells)<min_pixels:
            continue
        # Deterministic identifier based on the first occupied source pixel.
        body_id=f"{cells[0][0]}_{cells[0][1]}"
        usable=[]
        heights=[]
        for r,c in cells:
            x0,x1=max(-tx/2,c*dx-w/2),min(tx/2,(c+1)*dx-w/2)
            y0,y1=max(-ty/2,r*dy-h/2),min(ty/2,(r+1)*dy-h/2)
            if x0>=x1 or y0>=y1:
                continue
            usable.append((x0,x1,y0,y1))
            heights.append(terrain_height_cm((x0+x1)/2,(y0+y1)/2))
        if not usable:
            continue
        # This is an estimate, not a surveyed water level; a high percentile
        # limits widespread burial in coarse DEMs without changing the banks.
        level=float(overrides.get(body_id,np.percentile(heights,75)+12.0))
        if not np.isfinite(level):
            raise ValueError("Invalid water-level override")
        vertices=[]
        indices=[]
        keys={}
        def vertex(x,y):
            key=(round(x,5),round(y,5))
            if key not in keys:
                keys[key]=len(vertices)
                vertices.append([key[0],key[1],level])
            return keys[key]
        rectangles=usable
        if merge_runs:
            # Coalesce contiguous cells in each row. Planar strips preserve
            # the raster footprint and holes without one quad per pixel.
            rectangles=[]
            for x0,x1,y0,y1 in usable:
                if rectangles and abs(rectangles[-1][1]-x0)<1e-6 and rectangles[-1][2:]==(y0,y1):
                    previous=rectangles[-1]
                    rectangles[-1]=(previous[0],x1,y0,y1)
                else:
                    rectangles.append((x0,x1,y0,y1))
        for x0,x1,y0,y1 in rectangles:
            a,b,c,d=vertex(x0,y0),vertex(x1,y0),vertex(x1,y1),vertex(x0,y1)
            # Unreal front-face winding is clockwise viewed from above.
            indices.extend((a,c,b,a,d,c))
        bodies.append({"id":body_id,"level_cm":level,
            "level_source":"override" if body_id in overrides else "DEM 75th percentile + 12 cm",
            "visible_center_fraction":float(np.mean(np.asarray(heights)<level)),
            "raster_cell_count":len(usable),"mesh_quad_count":len(rectangles),
            "area_m2":sum((x1-x0)*(y1-y0) for x0,x1,y0,y1 in usable)/10000,
            "vertices_cm":vertices,"triangles":indices})
    return {"schema_version":1,"bodies":bodies,
            "limitations":"Raster shoreline; estimated flat water levels; no bathymetry or terrain carving."}
