"""Lightweight Augusta-shaped pine woods using CC0 scanned bark and needle cutouts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from build_canopy_trees import Mesh, write_glb
from build_turf_meshes import glb as write_opaque_glb

ROOT=Path(__file__).resolve().parents[1]
TEXTURES=ROOT/"assets/vegetation/augusta_pines"
OUT=Path("data/vegetation/augusta-pines-v2")
FORMS=("column","ridge","fan")
UP=np.array((0.,1.,0.))
GOLDEN=2.399963229728653


def cutout(mesh, base, axis, side, length, width, shade, tile):
    axis=axis/np.linalg.norm(axis)
    side=side-axis*np.dot(side,axis)
    if np.linalg.norm(side)<1e-6:
        return
    side=side/np.linalg.norm(side)
    normal=np.cross(side,axis)
    bb=side*width*.5
    # Two slightly bowed strips avoid giving the top of the trees one
    # unbroken flat highlight and cost just four triangles per needle card.
    u0,u1=tile*.5+.003,(tile+1)*.5-.003
    start=len(mesh.v)
    for z,v,warp in ((-.09,.993,0.),(.42,.49,.065),(.91,.008,0.)):
        a=base+axis*length*z+normal*length*warp
        mesh.vertex(a-bb,normal,(u0,v),shade)
        mesh.vertex(a+bb,normal,(u1,v),shade)
    for row in range(2):
        i=start+2*row
        mesh.i.extend((i,i+1,i+2,i+1,i+3,i+2))


def tree(form):
    variant=FORMS.index(form)
    rng=np.random.default_rng(18759+variant*273)
    wood,needles=Mesh(),Mesh()
    distant=Mesh()
    h=25.
    bias=rng.uniform(0.,np.pi*2.)
    sidebias=np.array((np.cos(bias),0.,np.sin(bias)))
    # Open trunks on the crowded forms; an older edge tree has a wider,
    # somewhat lower crown. The taper and lean never move the trunk's foot.
    live=(.70,.62,.58)[variant]
    width=(3.45,4.65,5.55)[variant]
    def stem(y):
        f=y/h
        return np.array((0.,y,0.))+sidebias*(.32*f*f+.29*f**5)

    y=np.array((0.,.14,.5,1.1,2.6,5.,8.,11.,14.,16.,18.,20.,22.,23.4,24.4))
    radii=(.36,.30,.27,.25,.22,.195,.174,.144,.113,.09,.067,.049,.032,.018,.006)
    for k,(a,b) in enumerate(zip(y[:-1],y[1:])):
        factor=rng.uniform(.86,1.)
        wood.tube(stem(a),stem(b),radii[k],radii[k+1],(.86*factor,.85*factor,.77*factor),9)
    for a,b,r0,r1 in ((0.,2.6,.32,.24),(2.6,9.,.24,.16),(9.,17.,.16,.085),(17.,24.6,.085,.004)):
        distant.tube(stem(a),stem(b),r0,r1,(.16,.105,.068),6)

    def tuft(center,radial,lat,rx,ry,rz,tint):
        # This opaque six-vertex silhouette replaces the needle textures at
        # distance. It follows the same scaffold, not a scaled Christmas tree.
        points=[center-radial*rx,center+radial*rx,center-lat*rz,center+lat*rz,
                center-UP*ry*.7, center+UP*ry]
        start=len(distant.v)
        for index,at in enumerate(points):
            n=at-center
            distant.vertex(at,n/np.linalg.norm(n),(0.,0.),tuple(c*tint*(1.06 if index==5 else 1.) for c in (.052,.105,.025)))
        for i,j,k in ((0,2,4),(2,1,4),(1,3,4),(3,0,4),(0,2,5),(2,1,5),(1,3,5),(3,0,5)):
            a,b,c=(points[node] for node in (i,j,k))
            if np.dot(np.cross(b-a,c-a),(a+b+c)/3-center)<0:
                j,k=k,j
            distant.i.extend((start+i,start+j,start+k))
    for k in range(5):
        angle=bias+GOLDEN*k
        radial=np.array((np.cos(angle),0.,np.sin(angle)))
        root=stem(.18)
        wood.tube(root,radial*rng.uniform(.32,.55)+UP*.045,.12,.025,(.79,.77,.70),6)
    for k in range(4):
        angle=bias+GOLDEN*k
        radial=np.array((np.cos(angle),0.,np.sin(angle)))
        root=stem(h*(live-.075+.014*k))
        wood.tube(root,root+radial*rng.uniform(.21,.50)+UP*.12,.047,.023,(.81,.80,.72),5)

    arms=(16,18,19)[variant]
    for k in range(arms):
        t=k/(arms-1)
        y=h*(live+(.965-live)*t)+rng.uniform(-.27,.28)
        angle=bias+k*GOLDEN+rng.uniform(-.4,.4)
        radial=np.array((np.cos(angle),0.,np.sin(angle)))
        lat=np.array((-radial[2],0.,radial[0]))
        w=width*(.67+.69*np.sin(np.pi*(.18+.73*t)))*max(.34,1.-.68*t)*rng.uniform(.72,1.21)
        w*=1.+(.07+.09*variant)*np.cos(angle-bias)
        root=stem(y)
        bend=root+radial*w*.49+UP*w*rng.uniform(-.16,.07)
        end=root+radial*w+UP*w*rng.uniform(-.03,.31)
        r=.090*(1.-.73*t)*rng.uniform(.86,1.18)
        wood.tube(root,bend,r,r*.55,(.91,.87,.79),7)
        wood.tube(bend,end,r*.55,r*.14,(.87,.83,.74),6)
        armlen=np.clip(w*.56,.76,2.1)
        tuft(end+radial*armlen*.41+UP*armlen*.38,radial,lat,armlen*.96,armlen*.57,armlen*.68,1.)
        tuft(bend+(end-bend)*.45+UP*armlen*.31,radial,lat,armlen*.73,armlen*.47,armlen*.90,.84)
        for j in range(6):
            u=.13+.15*j
            attach=bend+(end-bend)*u
            side=-1 if j%2==0 else 1
            sweep=radial*.48+lat*(side*rng.uniform(.52,.97))+UP*rng.uniform(.15,.48)
            tip=attach+sweep*w*rng.uniform(.20,.38)
            wood.tube(attach,tip,max(.009,r*.29),.006,(.86,.83,.75),5)
            for p in range(3):
                # Branch-specific directions, with inclined fans that still
                # show needle profiles from eye height and different yaws.
                spreads=(.53,-.54,.05)
                axis=radial*rng.uniform(.50,.82) + lat*spreads[p] + UP*rng.uniform(.31,.75)
                plane=(lat if p<2 else UP)+radial*rng.uniform(-.36,.36)+UP*rng.uniform(-.32,.32)
                length=np.clip(w*rng.uniform(.43,.72),.84,2.55)
                base=tip+lat*rng.uniform(-.28,.28)+UP*rng.uniform(-.13,.10)
                lit=rng.uniform(.74,1.05)
                cutout(needles,base,axis,plane,length,length*rng.uniform(.86,1.14),
                       (lit*.98,lit,lit*.93),(k+j+p)%2)

    for i in range(15):
        a=bias+i*GOLDEN
        d=np.array((np.cos(a),0.,np.sin(a)))
        lat=np.array((-d[2],0.,d[0]))
        base=stem(h*rng.uniform(.92,.972))+d*rng.uniform(.13,.78)
        cutout(needles,base,d*.65+UP*.52,lat,rng.uniform(.9,1.55),rng.uniform(.83,1.4),
               (.95,.99,.89),i%2)
    tuft(stem(24.2)+UP*.6,sidebias,np.array((-sidebias[2],0.,sidebias[0])),
         1.15,.65,1.,1.1)
    return (wood,needles),distant


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    tex=out/"textures"
    tex.mkdir(exist_ok=True)
    for name in ("bark.jpg","pine.png"):
        shutil.copyfile(TEXTURES/name,tex/name)
    bark=(tex/"bark.jpg").read_bytes()
    foliage=(tex/"pine.png").read_bytes()
    for form in FORMS:
        path=out/f"pine_{form}.glb"
        meshes,far=tree(form)
        count=sum(len(m.i)//3 for m in meshes)
        write_glb(path,meshes,bark,foliage)
        entry={"role":"pine","file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
               "source_url":"https://polyhaven.com/a/pine_tree_01",
               "license":"Original placement and mesh; Poly Haven Pine Tree 01 bark/needle maps adapted under CC0.",
               "augusta_pine_needles":True,"asset_revision":f"augusta_pine_v2_stable_{form}",
               "triangle_count":count,"generate_lods":True}
        (out/f"{form}.json").write_text(json.dumps({"schema_version":1,"assets":[entry]},indent=2)+"\n")
        far_count=len(far.i)//3
        far_path=out/f"far_{form}.glb"
        write_opaque_glb(far_path,tuple(np.asarray(x,dtype=t) for x,t in (
            (far.v,np.float32),(far.n,np.float32),(far.c,np.float32),(far.uv,np.float32),
            (np.reshape(far.i,(-1,3)),np.uint16))))
        far_entry={"role":"pine","file":far_path.name,"sha256":hashlib.sha256(far_path.read_bytes()).hexdigest(),
                   "source_url":"https://github.com/eparish1/ai-golfer",
                   "license":"Original low-detail silhouette","augusta_pine_far":True,
                   "asset_revision":f"augusta_pine_far_v2_{form}","triangle_count":far_count}
        (out/f"far_{form}.json").write_text(json.dumps({"schema_version":1,"assets":[far_entry]},indent=2)+"\n")
        print(f"{form}: {count} triangles ({len(meshes[1].i)//3} masked foliage), far {far_count} opaque triangles")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir",type=Path,default=OUT)
    build(p.parse_args().output_dir)
