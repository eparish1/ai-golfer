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
    allowed={PALETTE["rough"],PALETTE["woodland"]}
    allowed_grid=np.zeros((rows,cols),dtype=bool)
    for color in allowed:
        allowed_grid |= np.all(rgb==color,axis=2)
    occupied=[]
    # Pick irregular bed centers along the back of the green, then plant
    # overlapping silhouettes in each bed. No row/lattice in world space.
    beds=[]
    for _ in range(180):
        lateral=rng.uniform(-35,35)
        depth=rng.uniform(12,37) + .003*lateral*lateral
        center=green+forward*depth+side*lateral
        spacing=rng.uniform(5.5,9)
        if any(np.linalg.norm(center-other)<spacing for other in beds):
            continue
        beds.append(center)
        if len(beds)>=13:
            break
    for bed,center in enumerate(beds):
        base_role=rng.choice(("azalea_pink","azalea_magenta","azalea_white"),p=(.66,.27,.07))
        for _ in range(int(rng.integers(8,15))):
            x,y=center+side*rng.normal(0,2.1)+forward*rng.normal(0,1.45)
            height=float(rng.uniform(.58,1.22))
            radius=.91*height
            if abs(x)>w/2-radius-1 or abs(y)>h/2-radius-1:
                continue
            # Whole estimated shrub envelope must clear the mapped play surfaces.
            clearance=radius+.30
            l=int(((x-clearance)/w+.5)*cols); r=int(((x+clearance)/w+.5)*cols)
            t=int(((y-clearance)/h+.5)*rows); b=int(((y+clearance)/h+.5)*rows)
            if not allowed_grid[t:b+1,l:r+1].all():
                continue
            if any((x-a)**2+(y-b)**2<(.78*(radius+other))**2 for a,b,other in occupied):
                continue
            try:
                z=height_m(x,y)
            except ValueError:
                continue
            occupied.append((x,y,radius))
            role="azalea_pink" if rng.random()<.15 else str(base_role)
            plants.append({"role":role,"location_cm":[100*x,100*y,100*z],
                           "height_cm":100*height,"source":"reference_guided_artistic","bed":bed})
    return plants


def tree_role(x,y,source):
    # Stable spatial mix, independent of iteration order; not botanical survey.
    n=(int(round(x*10))*73856093 ^ int(round(y*10))*19349663)&0xffffffff
    return "broadleaf" if n%100<22 else "pine"
