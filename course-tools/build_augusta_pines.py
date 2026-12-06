"""Original mature Augusta-inspired pines; opaque, single material, one mesh per form."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from build_turf_meshes import glb

OUT = Path("data/vegetation/augusta-pines-v1")
FORMS = ("column", "ridge", "fan")
UP = np.array((0.,1.,0.))
TAU = 2 * np.pi
GOLDEN_ANGLE = 2.399963229728653


def tree(form):
    # Grow branch scaffolds first, then place irregular sprays around the ends.
    # Scale by measured/directed height at placement, not by crown width.
    variant = FORMS.index(form)
    rng = np.random.default_rng(7319 + 41 * variant)
    vertices, normals, colors, triangles = [], [], [], []
    bark = np.array((.25,.155,.092))
    needle = np.array((.055,.143,.025))
    # Most visual variation is in the live crown, not exaggerated trunk lean.
    widths = (.095, .126, .150)
    live_base = (.70,.64,.60)[variant]
    bias = rng.uniform(0.,TAU)
    spread = widths[variant]

    def vertex(p, n, c):
        vertices.append(p)
        normals.append(n)
        colors.append((*c, 1.))

    def stem(y):
        bend = .009*(y**2) + .008*(y**5)
        return np.array((np.cos(bias)*bend, y, np.sin(bias)*bend))

    def tube(points, radii, sides):
        start = len(vertices)
        # One coherent local basis avoids visible seams where tube sections meet.
        d = points[-1] - points[0]
        d /= np.linalg.norm(d)
        axis = np.array((0.,0.,1.)) if abs(d[2]) < .9 else np.array((1.,0.,0.))
        across = np.cross(axis,d)
        across /= np.linalg.norm(across)
        lateral = np.cross(d,across)
        phases = np.arange(sides)*TAU/sides
        noise = rng.uniform(.86,1.16,sides)
        for i,(p,r) in enumerate(zip(points,radii)):
            for j,a in enumerate(phases):
                n = across * np.cos(a) + lateral * np.sin(a)
                # Subtle reddish/grey longitudinal bark bands; no textures.
                c = bark * noise[j] * (1.1 if i == 0 else 1.)
                vertex(p+r*n,n,c)
        for row in range(len(points)-1):
            for j in range(sides):
                a=start+row*sides+j
                b=start+row*sides+(j+1)%sides
                triangles.extend(((a,b,a+sides),(b,b+sides,a+sides)))

    def cluster(center, radial, x, y, z, tone, sides=6):
        # Rounded/pebbled sub-crowns, no card alpha overdraw. Slightly flatter
        # bases and an irregular leaning outline keep the sprays from reading
        # as perfect spheres; neighboring lobes are deliberately separated.
        start=len(vertices)
        ortho=np.array((-radial[2],0.,radial[0]))
        vertex(center-UP*y, -UP, tone*.63)
        for row, (level, spread2) in enumerate(((-.48,.84),(.12,1.),(.64,.71))):
            for j in range(sides):
                a=j*TAU/sides+.13*row
                px,py,pz=np.cos(a)*spread2,level,np.sin(a)*spread2
                ripple=rng.uniform(.88,1.12)*(1.05 if (j+row)%2==0 else .96)
                py+=rng.uniform(-.07,.07)
                p=center + radial*(x*px*ripple+.14*x*level) + UP*(y*py) + ortho*(z*pz*ripple)
                n=radial*(px/x)+UP*(py/y)+ortho*(pz/z)
                n/=np.linalg.norm(n)
                vertex(p,n,tone*(.86+.26*(level+1)/2)*rng.uniform(.86,1.13))
        top=len(vertices)
        vertex(center+UP*y+radial*x*.14,UP,tone*1.13)
        for j in range(sides):
            k=(j+1)%sides
            triangles.append((start,start+1+j,start+1+k))
            for row in (0,1):
                a=start+1+row*sides+j
                b=start+1+row*sides+k
                triangles.extend(((a,a+sides,b),(b,a+sides,b+sides)))
            triangles.append((start+1+2*sides+j,top,start+1+2*sides+k))
        # Two narrow, solid brush tips extend past the perimeter. At player
        # distance they break up the smooth edge without alpha-tested cards.
        for j in (0,1):
            phase=rng.uniform(-.8,.8)+(-1 if j==0 else 1)*.75
            direction=radial*np.cos(phase)+ortho*np.sin(phase)
            across=np.array((-direction[2],0.,direction[0]))
            size=(x+z)*.5
            root=center+direction*size*.68+UP*y*rng.uniform(-.22,.30)
            tip=root+direction*size*rng.uniform(.48,.72)+UP*y*rng.uniform(.16,.65)
            points=(root-across*size*.24,
                    root+across*size*.24,
                    root+UP*y*.35,
                    tip)
            middle=sum(points)/4
            for a,b,c in ((0,1,2),(0,3,1),(0,2,3),(1,3,2)):
                normal=np.cross(points[b]-points[a],points[c]-points[a])
                if np.dot(normal,(points[a]+points[b]+points[c])/3-middle)<0:
                    normal=-normal
                    b,c=c,b
                normal/=np.linalg.norm(normal)
                start2=len(vertices)
                for i in (a,b,c):
                    vertex(points[i],normal,tone*(1.2 if i==3 else .91))
                triangles.append((start2,start2+1,start2+2))

    stem_z=(0.,.021,.17,.47,live_base,.78,.89,.96)
    tube([stem(y) for y in stem_z],(.012,.010,.0085,.0068,.005,.0037,.0023,.001),9)
    # Small broken-off limbs only, no whorls of foliage on the lower trunk.
    for i in range(3):
        y=live_base-.10+i*.026
        phi=bias+i*GOLDEN_ANGLE
        across=np.array((np.cos(phi),0.,np.sin(phi)))
        a=stem(y)
        tube([a,a+across*.009+UP*.006],(.0023,.0013),5)
    for j in range(15):
        t=j/14
        y=live_base+(.947-live_base)*t+rng.uniform(-.005,.006)
        angle=bias+j*GOLDEN_ANGLE+rng.uniform(-.37,.37)
        radial=np.array((np.cos(angle),0.,np.sin(angle)))
        lateral=np.array((-radial[2],0.,radial[0]))
        length=spread*(.74+.30*np.sin(np.pi*t))*(1.-.59*t)*rng.uniform(.78,1.19)
        # Bias the wider variant to one side rather than just enlarging it.
        length*=1.+(.06+.10*variant)*np.cos(angle-bias)
        root=stem(y)
        elbow=root+radial*length*.47+UP*length*rng.uniform(-.16,.10)
        end=root+radial*length+UP*length*rng.uniform(.14,.38)
        radius=.0036*(1.-.62*t)
        tube([root,elbow,end],(radius,radius*.55,radius*.28),6)
        tone=needle*rng.uniform(.78,1.36)*(1.+.18*t)
        # Separate sprays rise out of each arm and expose branch/sky gaps.
        for k,s in enumerate((-.70,.62,0.)):
            attach=elbow+(end-elbow)*(.42+.24*k)
            center=attach + radial*length*(.13+.11*k) + lateral*length*.42*s + UP*length*(.16+.1*k)
            tube([attach,center],(radius*.34,radius*.17),4)
            x=max(.010,length*rng.uniform(.26,.42))
            z=max(.011,length*rng.uniform(.25,.41))
            h=max(.007,length*rng.uniform(.135,.225))
            cluster(center,radial,x,h,z,tone*(.96+.08*k))
    # A crooked, low, lobed cap connects the high arms without a conical spire.
    for j in range(5):
        angle=bias+j*GOLDEN_ANGLE
        d=np.array((np.cos(angle),0.,np.sin(angle)))
        c=stem(.954+rng.uniform(-.018,.012))+d*rng.uniform(.011,.039)
        cluster(c,d,.029,.018,.024,needle*rng.uniform(1.,1.26))
    v=np.array(vertices,np.float32)
    # glTF is meters Y-up, exported at a plausible mature size.
    return v*25., np.array(normals,np.float32), np.array(colors,np.float32), np.zeros((len(v),2),np.float32), np.array(triangles,np.uint16)


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    for form in FORMS:
        path=out/f"pine_{form}.glb"
        geometry=tree(form)
        glb(path,geometry)
        entry={"role":"pine","file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
               "source_url":"https://github.com/eparish1/ai-golfer",
               "license":"Original project-generated geometry",
               "augusta_pine":True,"asset_revision":f"augusta_pine_v1_{form}",
               "triangle_count":len(geometry[-1]), "generate_lods":True}
        (out/f"{form}.json").write_text(json.dumps({"schema_version":1,"assets":[entry]},indent=2)+"\n")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir",type=Path,default=OUT)
    build(parser.parse_args().output_dir)
