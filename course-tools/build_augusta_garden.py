"""Original low-triangle Augusta planting: shaped leaf sprays and botanical blooms.

glTF Y-up in meters. Geometry and colors are baked; Unreal needs one opaque
material and one instance per existing plant, without a new runtime system.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from build_hole_foliage import SPECIES
from build_turf_meshes import glb

REVISION = "augusta_garden_v1"
# Existing mesh center, height and LOD0 triangle ceiling. Keep replacement
# transforms compatible with already-saved course maps.
OLD = {
    "azalea_pink": (.00975,-.01810,1.01797,10116),
    "azalea_white": (.07757,-.01148,1.02898,10056),
    "azalea_magenta": (.02674,-.00103,1.02544,10086),
    "camellia_rose": (.06282,.00860,1.16287,10416),
    "dogwood": (.00689,.00108,.86299,5212),
    "goldenbell": (.01818,.00329,.86241,5092),
    "firethorn": (-.02513,-.02424,.83269,4032),
    "redbud": (-.00163,-.00587,.89665,6968),
    "nandina": (.02497,-.00754,.89733,3792),
    "holly": (.03535,.03845,.80050,3312),
    "teaolive": (.02011,.01023,.80497,3432),
    "pinkdogwood": (.01405,-.00065,.88462,5388),
    "peach": (.00145,-.01071,.88792,6028),
    "crabapple": (-.00932,-.00340,.87861,5608),
    "magnolia": (-.00044,.01254,.88952,4388),
    "jasmine": (-.01881,.00650,.84511,4932),
    "cherry": (-.02912,.00245,.80086,3752),
}
AZ = {
    "azalea_pink": ("azalea", (.040,.095,.024),(.64,.174,.245),.31),
    "azalea_white": ("azalea", (.040,.101,.027),(.76,.70,.59),.28),
    "azalea_magenta": ("azalea", (.042,.092,.025),(.47,.105,.205),.33),
    "camellia_rose": ("camellia", (.024,.070,.020),(.57,.117,.194),.17),
}
UP = np.array([0.,1.,0.])
GOLDEN_ANGLE = 2.3999632297


def mesh(role):
    form, leaf, accent, bloom_chance = (AZ if role in AZ else SPECIES)[role]
    leaf, accent = np.array(leaf), np.array(accent)
    target_x,target_z,target_y,ceiling=OLD[role]
    rng=np.random.default_rng(64241+list(OLD).index(role))
    verts, colors = [], []

    def emit(a,b,c,cols):
        verts.extend((a,b,c)); colors.extend(cols)

    def tri(a,b,c,col):
        emit(a,b,c,(col,col,col))

    def unit(x):
        return x/max(float(np.linalg.norm(x)),1e-9)

    def basis(axis):
        n=unit(axis)
        ref=UP if abs(n[1])<.89 else np.array([1.,0.,0.])
        side=unit(np.cross(n,ref))
        return n,side,np.cross(n,side)

    def branch(a,b,r1,r2):
        _,side,out=basis(b-a)
        ring=[math.cos(t)*side+math.sin(t)*out for t in np.arange(4)*math.pi/2]
        bark=np.array([.082,.049,.029])
        for k in range(4):
            u,v=ring[k],ring[(k+1)%4]
            col=bark*(.78+.12*k)
            tri(a+u*r1,a+v*r1,b+u*r2,col)
            tri(a+v*r1,b+v*r2,b+u*r2,col)

    def blade(center,axis,length,width,col):
        n,u,w=basis(axis)
        angle=rng.uniform(-.72,.72)
        u,w=u*math.cos(angle)+w*math.sin(angle),w*math.cos(angle)-u*math.sin(angle)
        stem=center-n*length*.47
        tip=center+n*length*.55-w*length*.067
        ridge=center+w*length*.065
        # Rounded margins read as leaves, not diamonds or loose polygon chips.
        near=center-n*length*.24
        far=center+n*length*.29
        rim=(stem,near+u*width*length*.79,far+u*width*length*.71,tip,
             far-u*width*length*.77,near-u*width*length*.87)
        for j,s in enumerate((.85,.97,1.08,1.11,.99,.89)):
            emit(rim[j],rim[(j+1)%6],ridge,(col*s,col*(s*.96),col*1.04))

    def leaf_pad(center,scale,col):
        # Interior layers are overlapping leaves too: no faceted solid balls.
        # Radial branch-tip sprays give the shade and texture of several
        # tightly spaced leaves without adding a card material or another draw.
        phase=rng.uniform(0,2*math.pi)
        for j in range(8):
            angle=phase+j*GOLDEN_ANGLE
            axis=np.array([math.cos(angle),rng.uniform(-.18,.34),math.sin(angle)])
            offsets=axis*scale*(.39 if j<5 else .54)
            pos=center+offsets+UP*scale[1]*(.39 if j<5 else -.20)
            blade(pos,axis,float(np.max(scale)) *.88*rng.uniform(.85,1.19),.31,
                  col*rng.uniform(.66,1.19))

    def flower(center,axis,r):
        n,u,w=basis(axis)
        phase=rng.uniform(0,2*math.pi)
        col=accent*rng.uniform(.79,1.13)
        lobes=4 if role in ("dogwood","pinkdogwood","goldenbell") else 5
        # A small funnel with jointed silhouette and five rounded lobes.
        for i in range(lobes):
            angle=phase+i*2*math.pi/lobes
            d=math.cos(angle)*u+math.sin(angle)*w
            s=-math.sin(angle)*u+math.cos(angle)*w
            throat=center+d*r*.13
            petal=center+d*r*.58+n*r*.23
            a=petal+s*r*.41
            b=petal-s*r*.41
            tip=center+d*r+n*r*.42
            emit(throat,b,petal,(col*.49,col*.86,col))
            emit(throat,petal,a,(col*.57,col,col*.87))
            emit(b,tip,petal,(col*.83,col*1.14,col))
            emit(petal,tip,a,(col,col*1.12,col*.86))

    def berry(p,r):
        a=np.eye(3)*r
        for i in (-1,1):
            for j in (-1,1):
                for k in (-1,1):
                    tri(p+a[0]*i,p+a[1]*j,p+a[2]*k,accent*(.80+.11*j))

    is_tree=form=="tree"
    is_az=form in ("azalea","camellia")
    canopy_count=33 if is_az else 24 if is_tree else 16 if ceiling<3900 else 20
    if is_tree: branch(np.zeros(3),UP*.82,.023,.003)
    for k in range(canopy_count):
        t=(k+.5)/canopy_count
        angle=k*GOLDEN_ANGLE+rng.uniform(-.20,.20)
        radial=np.array([math.cos(angle),0.,math.sin(angle)])
        profile=1.+.18*math.sin(3*angle+.45)+.09*math.cos(2*angle-.8)
        if form=="azalea":
            spread=.70*math.sin(1.43*t+.13)
            high=.94-.66*t
        elif form=="camellia":
            spread=.52*math.sin(1.38*t+.29)
            high=.99-.71*t
        elif is_tree:
            spread=(.13+.39*math.sin(math.pi*t**.61))*profile
            high=.97-.45*t
        elif form=="arch":
            spread=.19+.37*t
            high=.92-.52*t
        elif form=="cane":
            spread=.15+.25*t
            high=1.0-.35*t
        else:
            spread=.58*math.sin(1.39*t+.11)
            high=.91-.68*t
        center=radial*(profile*spread)+UP*(high+rng.uniform(-.055,.065))
        base=UP*max(0.,center[1]-.41) if is_tree else radial*.025
        bend=base+(center-base)*.55+(UP*.10 if form=="arch" else UP*.035)
        branch(base,bend,.013 if is_tree else .0055,.0047 if is_tree else .0027)
        branch(bend,center,.0048 if is_tree else .003,.0017)
        count=24 if is_az else 14 if is_tree else 11 if ceiling<3900 else 14
        if role=="magnolia": count-=2
        extent=np.array([.119,.095,.119])*(1.13 if is_tree else 1.0)*(1+.18*math.sin(k*4.1))
        cluster_color=leaf*(.74+.48*(1-t))*rng.uniform(.81,1.33)
        leaf_pad(center-radial*.019,extent*np.array([1.04,1.28,1.04]),cluster_color)
        if k%4==0 and is_az:
            leaf_pad((center+bend)*.5,extent*np.array([.84,.87,.84]),cluster_color*.83)
        # Place each group on a branch tip, with a denser lower skirt on shrubs.
        candidate=None
        for j in range(count):
            vec=unit(rng.normal(size=3))*rng.uniform(.29,1.)
            pos=center+extent*vec+radial*rng.uniform(-.038,.054)
            pos[1]=max(.07,pos[1])
            orient=radial*.57+UP*.27+rng.normal(0,.54,3)
            size=rng.uniform(.047,.092)*(1.10 if form=="camellia" or role=="magnolia" else 1.)
            if not is_tree: size*=1.43
            if role=="goldenbell": size*=.79
            if role=="teaolive": size*=1.06
            leaf_width=.30 if role in ("teaolive","holly","magnolia","camellia_rose") else .236
            blade(pos,orient,size,leaf_width,cluster_color*rng.uniform(.78,1.28))
            if candidate is None or pos[1]>candidate[1]: candidate=pos
        # Patches follow selected shoots, not uniformly distributed confetti.
        # Their sizes encode species/relative habit, not a botanical survey.
        if rng.random()<bloom_chance*(1.+.37*math.sin(angle*2+.8)):
            for j in range(int(rng.integers(3,7) if is_az else rng.integers(2,5))):
                p=candidate+radial*.012+UP*.006+rng.normal(0,.028 if is_az else .019,3)
                if role in ("firethorn","nandina","holly"):
                    berry(p,rng.uniform(.010,.015))
                else:
                    r=rng.uniform(.027,.046) if is_az else rng.uniform(.012,.028)
                    flower(p,UP*.70+radial*.68+rng.normal(0,.28,3),r)
                    if role=="camellia_rose":
                        flower(p+UP*r*.17,UP+radial*.5,r*.58)
    # Ground the skirt, especially where a bush is viewed at putting height.
    if not is_tree:
        for k in range(52 if is_az else 38):
            angle=rng.uniform(0,2*math.pi)
            radial=np.array([math.cos(angle),0.,math.sin(angle)])
            pos=radial*rng.uniform(.23,.48)+UP*rng.uniform(.085,.34)
            if k%5==0:
                leaf_pad(pos,np.array([.114,.08,.111]),leaf*.95)
            blade(pos,radial+rng.normal(0,.40,3),rng.uniform(.098,.16),.31,leaf*rng.uniform(.63,1.07))
    v=np.asarray(verts,np.float32)
    # Keep vertical size and old bounding-box center; validate against the
    # existing map's authored instance offsets and no bigger geometry budget.
    minimum,maximum=v.min(0),v.max(0)
    v[:,1]=(v[:,1]-minimum[1])*target_y/(maximum[1]-minimum[1])
    for axis,target in ((0,target_x),(2,target_z)):
        v[:,axis]+=target-(minimum[axis]+maximum[axis])*.5
    i=np.arange(len(v),dtype=np.uint16).reshape(-1,3)
    n=np.cross(v[i[:,1]]-v[i[:,0]],v[i[:,2]]-v[i[:,0]])
    length=np.linalg.norm(n,axis=1)
    if len(i)>ceiling or len(v)>=65536 or np.min(length)<1e-8:
        raise ValueError(f"{role}: invalid geometry or budget {len(i)}/{ceiling}")
    n=np.repeat(n/length[:,None],3,axis=0)
    c=np.column_stack((np.clip(np.asarray(colors),0.,1.),np.ones(len(v)))).astype(np.float32)
    return v,n,c,np.zeros((len(v),2),np.float32),i


def build(out,roles=tuple(OLD)):
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    entries=[]
    for role in roles:
        geo=mesh(role)
        raw=out/f"{role}_{REVISION}.glb"
        glb(raw,geo)
        entries.append({"role":role,"file":raw.name,"asset_revision":REVISION,
                        "sha256":hashlib.sha256(raw.read_bytes()).hexdigest(),
                        "source_url":"https://github.com/eparish1/ai-golfer",
                        "license":"Original project-generated geometry and colors",
                        "flower_mesh":True,"generate_lods":True,
                        "triangle_count":len(geo[-1])})
    tmp=out/"assets.tmp"
    tmp.write_text(json.dumps({"schema_version":1,"assets":entries},indent=2)+"\n")
    tmp.replace(out/"assets.json")
    return entries


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    opts=parser.parse_args()
    for a in build(opts.out):
        print(f"{a['role']}: {a['triangle_count']} triangles (was {OLD[a['role']][3]})")
