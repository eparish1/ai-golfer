"""Sample an Unreal heightfield in centered course coordinates."""
import math
import numpy as np

def terrain_sampler(m,payload):
    n=int(m["size"])
    sx,sy,sz=map(float,m["scale"])
    ex,ey=map(float,m["extent_cm"])
    if n<2 or len(payload)!=2*n*n or min(sx,sy,sz)<=0:
        raise ValueError("Invalid existing landscape")
    if not (math.isclose(ex,sx*(n-1),rel_tol=1e-8) and math.isclose(ey,sy*(n-1),rel_tol=1e-8)):
        raise ValueError("Landscape extent mismatch")
    z=(np.frombuffer(payload,dtype="<u2").astype(float).reshape(n,n)-32768)*sz/128
    def sample(x,y):
        gx=np.clip(np.asarray(x)/sx+(n-1)/2,0,n-1)
        gy=np.clip(np.asarray(y)/sy+(n-1)/2,0,n-1)
        i=np.minimum(gx.astype(int),n-2)
        j=np.minimum(gy.astype(int),n-2)
        u,v=gx-i,gy-j
        return (1-v)*((1-u)*z[j,i]+u*z[j,i+1])+v*((1-u)*z[j+1,i]+u*z[j+1,i+1])
    return sample
