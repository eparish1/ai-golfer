"""Visual shoreline masks, not additional surveyed geography."""
import numpy as np
from surface_map import PALETTE


def distance_band(seed, dx, dy, radius):
    """Approximate metric distance by propagating an eight-neighbor stencil."""
    if min(dx,dy,radius)<=0:
        raise ValueError("Expected positive pixel dimensions and radius")
    d=np.where(seed,0.,np.inf)
    for _ in range(int(np.ceil(radius/min(dx,dy)))+1):
        p=np.pad(d,1,constant_values=np.inf)
        updated=np.minimum.reduce([d,p[:-2,1:-1]+dy,p[2:,1:-1]+dy,
            p[1:-1,:-2]+dx,p[1:-1,2:]+dx,
            p[:-2,:-2]+np.hypot(dx,dy),p[:-2,2:]+np.hypot(dx,dy),
            p[2:,:-2]+np.hypot(dx,dy),p[2:,2:]+np.hypot(dx,dy)])
        if np.array_equal(updated,d):
            break
        d=updated
    return d


def fade(distance,radius):
    t=np.clip(1-distance/radius,0,1)
    return t*t*(3-2*t)


def detail_masks(rgb,extent_m):
    """RGB channels: wet bank, green collar, bunker lip. All linear weights."""
    rgb=np.asarray(rgb)
    if rgb.ndim!=3 or rgb.shape[2]!=3:
        raise ValueError("Expected classified RGB raster")
    rows,cols=rgb.shape[:2]
    dx,dy=extent_m[0]/cols,extent_m[1]/rows
    if min(dx,dy)<.1 or max(dx,dy)>10:
        raise ValueError("Detail mask pixel spacing outside supported range")
    def mask(name):
        return np.all(rgb==PALETTE[name],axis=2)
    water,green,sand=mask("water"),mask("green"),mask("bunker")
    natural=mask("rough")|mask("woodland")
    turf=mask("rough")|mask("fairway")|mask("tee")
    wet=fade(distance_band(water,dx,dy,2.5),2.5)*natural
    collar=fade(distance_band(green,dx,dy,2.0),2.0)*turf
    lip=fade(distance_band(sand,dx,dy,1.5),1.5)*turf
    return np.rint(np.stack([wet,collar,lip])*255).astype(np.uint8)
