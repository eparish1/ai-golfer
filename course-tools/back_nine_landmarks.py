"""Map named bridge footprints and the No. 18 clubhouse backdrop."""

import numpy as np
from rasterio.warp import transform
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon, box

from bridge_geometry import build_bridge
from fetch_hogan_bridge import parse

BRIDGES = {
    "hogan": (927385548,"Ben Hogan Bridge",3,55.),
    "nelson": (929398331,"Byron Nelson Bridge",2,37.),
    "sarazen": (931220941,"Gene Sarazen Bridge",1,16.),
}
CLUBHOUSE_ID=871993726


def named_way(osm, identifier, name):
    def matched(w):
        return w["type"]=="way" and w["id"]==identifier and name in w.get("tags",{}).get("name","").casefold()
    way=next((w for w in osm["elements"] if matched(w)),None)
    if not way:
        raise ValueError(f"OSM input lacks named landmark {name} ({identifier})")
    if way.get("geometry"):
        return way
    by_id={n["id"]:n for n in osm["elements"] if n["type"]=="node"}
    if any(i not in by_id for i in way.get("nodes",[])):
        raise ValueError(f"OSM input has incomplete geometry for {name}")
    return {**way,"geometry":[by_id[i] for i in way["nodes"]]}


def clubhouse_mesh(poly, z, source, *, cabin=False):
    """White exterior, roof and shaded two-story porch, not interior geometry."""
    cx,cy=poly.centroid.coords[0]
    bounds=poly.bounds
    vertices,normals,uv,wall,roof=[],[],[],[],[]
    def tri(a,b,c,dest,normal=None):
        a,b,c=map(np.asarray,(a,b,c))
        n=np.cross(b-a,c-a)
        le=np.linalg.norm(n)
        if le<1e-7:return
        n=n/le
        if normal is not None and np.dot(n,normal)<0:
            b,c,n=c,b,-n
        i=len(vertices)
        vertices.extend((a.tolist(),b.tolist(),c.tolist()))
        normals.extend([n.tolist()]*3)
        uv.extend([[p[0]/220.,p[1]/220.] for p in (a,b,c)])
        dest.extend((i,i+2,i+1))
    def quad(a,b,c,d,dest,normal=None):
        tri(a,b,c,dest,normal)
        tri(a,c,d,dest,normal)
    def wallring(coords,z0,z1,dest):
        for a,b in zip(coords,coords[1:]):
            a,b=np.asarray(a)-[cx,cy],np.asarray(b)-[cx,cy]
            quad([*a,z0],[*b,z0],[*b,z1],[*a,z1],dest,[b[1]-a[1],a[0]-b[0],0.])
    from shapely.geometry.polygon import orient
    poly=orient(poly,sign=1.)
    eave=465. if cabin else 690.
    wallring(list(poly.exterior.coords),-270.,eave,wall)
    for ring in poly.interiors:
        wallring(list(ring.coords),-270.,eave,wall)
    if cabin:
        # Form a pitched ridge along the long axis of the mapped footprint.
        from shapely import affinity
        rect=np.asarray(poly.minimum_rotated_rectangle.exterior.coords)[:4]
        dirs=np.roll(rect,-1,axis=0)-rect
        d=dirs[np.argmax(np.linalg.norm(dirs,axis=1))]
        angle=float(np.degrees(np.arctan2(d[1],d[0])))
        local=affinity.rotate(poly,-angle,origin=(cx,cy))
        x0,y0,x1,y1=local.bounds
        mid=.5*(y0+y1)
        rise=lambda y: 220.*max(0.,1.-abs(y-mid)/max(1.,.5*(y1-y0)))
        co,si=np.cos(np.radians(angle)),np.sin(np.radians(angle))
        def world(x,y,z):
            a,b=x-cx,y-cy
            return [co*a-si*b,si*a+co*b,z]
        for lo,hi in ((y0-1.,mid),(mid,y1+1.)):
            half=local.intersection(box(x0-1.,lo,x1+1.,hi))
            for face in constrained_delaunay_triangles(half).geoms:
                xy=list(face.exterior.coords)[:3]
                tri(*[world(x,y,eave+rise(y)) for x,y in xy],roof,[0,0,1])
            for part in (list(half.geoms) if half.geom_type=="MultiPolygon" else [half]):
                if part.geom_type!="Polygon":continue
                for a,b in zip(part.exterior.coords,list(part.exterior.coords)[1:]):
                    if abs(a[1]-mid)<1e-6 and abs(b[1]-mid)<1e-6:continue
                    quad(world(*a,eave),world(*b,eave),world(*b,eave+rise(b[1])),world(*a,eave+rise(a[1])),wall)
    else:
        for face in constrained_delaunay_triangles(poly).geoms:
            xy=list(face.exterior.coords)[:3]
            tri(*[[x-cx,y-cy,705.] for x,y in xy],roof,[0,0,1])
    # Authored south-facing gallery with evenly spaced columns. This is a
    # view-facing silhouette; source footprint does not specify architecture.
    from shapely.geometry import LineString
    y=bounds[3]-(210. if cabin else 500.)
    segments=poly.intersection(LineString([(bounds[0],y),(bounds[2],y)]))
    ranges=list(segments.geoms) if hasattr(segments,"geoms") else [segments]
    spans=[s for s in ranges if isinstance(s,LineString) and s.length>(800. if cabin else 1200.)]
    if spans:
        x0,_,x1,_=max(spans,key=lambda s:s.length).bounds
        y0,y1=y-cy,y-cy+(330. if cabin else 565.)
        x0,x1=x0-cx,x1-cx
        for level in ((255.,) if cabin else (285.,550.)):
            quad([x0,y0,level],[x1,y0,level],[x1,y1,level],[x0,y1,level],wall,[0,0,1])
            quad([x0,y1,level-40],[x1,y1,level-40],[x1,y1,level],[x0,y1,level],wall,[0,1,0])
        for x in np.linspace(x0+30,x1-30,max(3,int((x1-x0)/260.))):
            a=x+22;b=x-22;c=y1-62;d=y1-18
            for k,l in zip([(b,c),(a,c),(a,d),(b,d)],[(a,c),(a,d),(b,d),(b,c)]):
                top=255. if cabin else 550.
                quad([*k,-25.],[*l,-25.],[*l,top],[*k,top],wall,
                     [l[1]-k[1],k[0]-l[0],0.])
    return {"schema_version":1,"name":"Clubhouse backdrop","center_cm":[cx,cy,z],
            "yaw_deg":0.,"source":source,"vertices_cm":vertices,"normals":normals,"uv":uv,
            "triangles":wall+roof,"stone_index_count":len(wall),"kind":"clubhouse"}


def landmarks(osm, m, sample):
    geo=m["georeference"];w,h=m["extent_cm"]
    def convert(pts):
        ex,ny=transform("EPSG:4326",geo["crs_wkt"],[g["lon"] for g in pts],[g["lat"] for g in pts])
        return np.column_stack((np.array(ex)-geo["origin_easting_m"],geo["origin_northing_m"]-np.array(ny)))*100
    result=[]
    for key,(identifier,name,arches,rise) in BRIDGES.items():
        way=named_way(osm,identifier,key)
        conf=parse({"elements":[way]},key)
        conf.update(name=name,arch_count=arches,rise_cm=rise)
        mesh=build_bridge(conf,geo,lambda x,y:float(sample(x*100,y*100))/100.)
        mesh.update(kind="bridge")
        result.append(mesh)
    way=named_way(osm,CLUBHOUSE_ID,"clubhouse")
    poly=Polygon(convert(way["geometry"]))
    # Far north rear of the building lies outside the back-nine DEM.
    visible=poly.intersection(box(-w/2+250.,-h/2+250.,w/2-250.,h/2-250.))
    if visible.geom_type=="MultiPolygon":
        visible=max(visible.geoms,key=lambda p:p.area)
    if not visible.is_valid or visible.area<.7*poly.area:
        raise ValueError("Mapped clubhouse does not sufficiently overlap the back-nine DEM")
    z=float(sample(*visible.representative_point().coords[0]))
    result.append(clubhouse_mesh(visible,z,f"OSM way {CLUBHOUSE_ID} (ODbL 1.0); clipped footprint and stylized exterior"))
    return result
