"""Art direction for the Hole 12 benchmark, explicitly not surveyed geometry.

The mapped tee/green direction and classified raster drive planting. The
original DEM and mapped tree records remain untouched. All generated detail is
deterministic, local, and identified as artistic in the export manifest.
"""
import numpy as np
from surface_map import PALETTE


def bunker_relief(rgb, vertex_rgb, dx, dy, max_depth_m=0.0):
    """Bounded, smoothly feathered basin on coarse source data, opt-in only.

    Distance from the mapped sand edge is approximated by repeated erosion.
    This is not a reconstruction of the actual bunker floor or lip.
    """
    if not 0 <= max_depth_m <= .6:
        raise ValueError("Bunker detail must be between 0 and 0.6 m")
    sand=np.all(vertex_rgb==PALETTE["bunker"],axis=2)
    if max_depth_m==0 or not sand.any():
        return np.zeros(sand.shape)
    steps=max(1,int(np.ceil(3/min(dx,dy))))
    inside=sand.copy()
    distance=np.zeros(sand.shape,dtype=float)
    for i in range(steps):
        distance[inside]+=1
        padded=np.pad(inside,1,constant_values=False)
        inside=(padded[1:-1,1:-1]&padded[:-2,1:-1]&padded[2:,1:-1]
                &padded[1:-1,:-2]&padded[1:-1,2:])
        if not inside.any():
            break
    t=np.clip((distance-.5)*min(dx,dy)/3,0,1)
    return -max_depth_m*t*t*(3-2*t)


def planting(rgb, extent_m, viewpoint, height_m, seed=1212):
    """Produce shrub clusters behind the mapped green, not invented survey points."""
    rows,cols=rgb.shape[:2]
    w,h=extent_m
    tee=np.array([viewpoint["x"],viewpoint["z"]],dtype=float)
    green=np.array([viewpoint["target_x"],viewpoint["target_z"]],dtype=float)
    forward=green-tee
    norm=np.linalg.norm(forward)
    if norm<1:
        raise ValueError("Tee/green direction is degenerate")
    forward/=norm
    side=np.array([-forward[1],forward[0]])
    rng=np.random.default_rng(seed)
    plants=[]
    def color_at(x,y):
        c=int((x/w+.5)*cols)
        r=int((y/h+.5)*rows)
        if not(0<=r<rows and 0<=c<cols):
            return None
        return tuple(rgb[r,c])
    allowed={PALETTE["rough"],PALETTE["woodland"]}
    occupied=[]
    # Irregular bands behind the green. Preserve open turf, sand and water;
    # flowers are arranged in drifts rather than a uniform row.
    for lateral in np.arange(-36,37,3.2):
        for depth in (12,17,23,31):
            center=green+forward*(depth+rng.uniform(-2,2))+side*(lateral+rng.uniform(-1.3,1.3))
            if rng.random()<.22:
                continue
            color=("azalea_pink" if rng.random()<.58 else "azalea_white" if rng.random()<.40 else "azalea_magenta")
            for _ in range(int(rng.integers(2,5))):
                x,y=center+rng.uniform(-1.8,1.8,2)
                if abs(x)>w/2-2 or abs(y)>h/2-2 or color_at(x,y) not in allowed:
                    continue
                # Avoid encroaching on mapped playing surfaces and banks.
                if any(color_at(x+u,y+v) not in allowed for u,v in ((1,0),(-1,0),(0,1),(0,-1))):
                    continue
                if any((x-a)**2+(y-b)**2<1.1**2 for a,b in occupied):
                    continue
                try:
                    z=height_m(x,y)
                except ValueError:
                    continue
                occupied.append((x,y))
                plants.append({"role":color,"location_cm":[100*x,100*y,100*z],
                    "height_cm":float(rng.uniform(95,190)),"source":"reference_guided_artistic"})
    return plants


def tree_role(x,y,source):
    # Stable spatial mix, independent of iteration order; not botanical survey.
    n=(int(round(x*10))*73856093 ^ int(round(y*10))*19349663)&0xffffffff
    return "broadleaf" if n%100<22 else "pine"
