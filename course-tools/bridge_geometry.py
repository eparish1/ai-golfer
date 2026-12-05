"""Approximate Hogan Bridge mesh; location and dimensions must be supplied.

The endpoint coordinates must be independently verified. The arch profile is
reference-inspired rather than a survey. Geometry in centered Unreal cm.
"""
import math
import numpy as np
from rasterio.warp import transform


def bridge_mesh(length, width, rise, bank_a, bank_b, base, arch_count=3):
    """All dimensions in cm. X along span; Y across span; Z up."""
    if not (500<=length<=6000 and 120<=width<=500 and 10<=rise<=200
            and min(bank_a,bank_b)-base>=60 and max(bank_a,bank_b)-base<=800):
        raise ValueError("Implausible bridge dimensions or elevations")
    verts, normals, uv, faces, deck_faces = [], [], [], [], []
    def quad(p,q,r,s, outward, turf=False):
        points=np.array([p,q,r,s],dtype=float)
        n=np.cross(points[1]-points[0],points[2]-points[0])
        mag=np.linalg.norm(n)
        if mag<1e-8:
            return
        n/=mag
        if np.dot(n,outward)<0:
            points=points[[0,3,2,1]]
            n=-n
        # UE front face clockwise, normal explicitly outward.
        start=len(verts)
        verts.extend(points.tolist())
        normals.extend([n.tolist()]*4)
        # Global planar projection across adjacent segments, at the 1.5 m
        # photographed masonry tile scale; no per-segment texture reset.
        axis=int(np.argmax(np.abs(n)))
        axes={0:(1,2),1:(0,2),2:(0,1)}[axis]
        uv.extend([[float(t[axes[0]]/150),float(t[axes[1]]/150)] for t in points])
        (deck_faces if turf else faces).extend([start,start+2,start+1,start,start+3,start+2])
    def deck(x):
        t=x/length+.5
        return bank_a*(1-t)+bank_b*t+rise*4*t*(1-t)
    # Three rounded arch openings; masonry piers between them.
    half=length/2
    if arch_count not in (1,2,3):
        raise ValueError("Unsupported bridge arch count")
    spacing=length/arch_count
    radius=.36*spacing
    centers=[(k-(arch_count-1)/2)*spacing for k in range(arch_count)]
    clear=min(bank_a,bank_b)-base-35
    arch_height=max(20,min(radius*.72,clear*.88))
    def bottom(x):
        d=min(abs(x-c) for c in centers)
        return base+arch_height*math.sqrt(max(0,1-(d/radius)**2)) if d<radius else base
    xs=sorted(set(np.linspace(-half,half,121).tolist()+[c+d*radius for c in centers for d in (-1,0,1)]))
    y=width/2
    wall=22
    for a,b in zip(xs,xs[1:]):
        low_a,low_b=bottom(a),bottom(b)
        top_a,top_b=deck(a),deck(b)
        # Deck and soffit.
        quad((a,-y,top_a),(b,-y,top_b),(b,y,top_b),(a,y,top_a),(0,0,1),turf=True)
        quad((a,-y,low_a),(a,y,low_a),(b,y,low_b),(b,-y,low_b),(0,0,-1))
        for sign in (-1,1):
            edge=sign*y
            inner=sign*(y-wall)
            quad((a,edge,low_a),(b,edge,low_b),(b,edge,top_b+45),(a,edge,top_a+45),(0,sign,0))
            quad((a,inner,top_a),(a,inner,top_a+45),(b,inner,top_b+45),(b,inner,top_b),(0,-sign,0))
            quad((a,inner,top_a+45),(a,edge,top_a+45),(b,edge,top_b+45),(b,inner,top_b+45),(0,0,1))
    for x,sign in ((-half,-1),(half,1)):
        z=deck(x)
        quad((x,-y,base),(x,y,base),(x,y,z),(x,-y,z),(sign,0,0))
        for side in (-1,1):
            e=side*y;i=side*(y-wall)
            quad((x,i,z),(x,e,z),(x,e,z+45),(x,i,z+45),(sign,0,0))
    return {"vertices_cm":verts,"normals":normals,"uv":uv,"triangles":faces+deck_faces,"deck_triangle_count":len(deck_faces),"stone_index_count":len(faces)}


def build_bridge(config, geo, terrain_height):
    """Explicit WGS84 endpoints; local heights from the same exported terrain."""
    if config.get("schema_version")!=1 or not config.get("source"):
        raise ValueError("Bridge config requires schema_version and endpoint provenance")
    endpoints=np.asarray(config["endpoints_lon_lat"],dtype=float)
    if endpoints.shape!=(2,2) or not np.isfinite(endpoints).all():
        raise ValueError("Expected two verified lon/lat endpoints")
    e,n=transform("EPSG:4326",geo["crs_wkt"],endpoints[:,0].tolist(),endpoints[:,1].tolist())
    xy=np.column_stack((np.array(e)-geo["origin_easting_m"],geo["origin_northing_m"]-np.array(n)))*100
    delta=xy[1]-xy[0]
    length=float(np.linalg.norm(delta))
    a,b=[100*terrain_height(*(p/100)) for p in xy]
    # Deck meets bank elevations. Bottom height is visual assumption.
    base=min(a,b)-float(config.get("foundation_depth_cm",170))
    mesh=bridge_mesh(length,float(config.get("width_cm",230)),float(config.get("rise_cm",55)),a,b,base,config.get("arch_count",3))
    mesh.update({"schema_version":1,"name":config.get("name","Hogan Bridge - reference approximation"),
        "center_cm":[*xy.mean(axis=0).tolist(),0],"yaw_deg":math.degrees(math.atan2(delta[1],delta[0])),
        "span_cm":length,"source":config["source"],"endpoints_lon_lat":endpoints.tolist(),
        "limitations":"Verified endpoint input; arch proportions, foundation, width and parapets are artistic estimates."})
    return mesh
