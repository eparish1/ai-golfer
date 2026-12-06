"""Small original 3-D scenery meshes for the Augusta hole details (Y up, metres)."""
import hashlib
import numpy as np
from build_turf_meshes import glb

# silhouette, linear leaf and accent colors, foliage density. Blooms and fruit
# sit on individual twigs, rather than continuous rings or billboard sprays.
SPECIES = {
    "dogwood":   ("tree", (.047,.117,.033), (.78,.76,.66),  .29),
    "goldenbell":("arch", (.082,.129,.026), (.74,.45,.065), .33),
    "chinesefir":("spire",(.027,.098,.043), (.100,.18,.064),0.),
    "firethorn": ("mound",(.032,.099,.027), (.55,.091,.022),.15),
    "redbud":    ("tree", (.069,.133,.038), (.48,.094,.245),.38),
    "nandina":   ("cane", (.143,.135,.036), (.43,.071,.044),.13),
    "holly":     ("mound",(.025,.076,.023), (.47,.063,.043),.075),
}
# Appended so original back-nine geometry and deterministic seeds stay unchanged.
FRONT_SPECIES = {
    "teaolive": ("mound",(.035,.107,.027),(.87,.78,.54),.13),
    "pinkdogwood": ("tree",(.048,.13,.039),(.74,.32,.43),.28),
    "peach": ("tree",(.053,.141,.036),(.83,.24,.43),.32),
    "crabapple": ("tree",(.047,.099,.028),(.83,.49,.58),.28),
    "magnolia": ("tree",(.029,.091,.023),(.86,.80,.67),.16),
    "juniper": ("spire",(.028,.089,.064),(.11,.18,.17),0.),
    "pampas": ("grass",(.128,.147,.044),(.63,.48,.29),.22),
    "jasmine": ("arch",(.055,.13,.036),(.93,.64,.041),.27),
    "cherry": ("mound",(.044,.119,.038),(.82,.83,.66),.17),
}
FRONT_ROLES=tuple(FRONT_SPECIES)
SPECIES.update(FRONT_SPECIES)
REVISION="hole_botany_v1"


def foliage(role):
    form,leaf,accent,density=SPECIES[role]
    leaf,accent=np.array(leaf),np.array(accent)
    rng=np.random.default_rng(4200+list(SPECIES).index(role))
    points,normals,colors=[],[],[]
    up=np.array([0.,1.,0.])
    def tri(a,b,c,col):
        n=np.cross(b-a,c-a)
        s=np.linalg.norm(n)
        if s>1e-9:
            points.extend((a,b,c));normals.extend((n/s,)*3)
            colors.extend([(float(col[0]),float(col[1]),float(col[2]),1.)]*3)
    def plane(n):
        n=n/np.linalg.norm(n)
        ref=up if abs(n[1])<.85 else np.array([1.,0.,0.])
        u=np.cross(n,ref);u/=np.linalg.norm(u)
        return u,np.cross(n,u),n
    def limb(a,b,r,end_scale=.38):
        u,v,_=plane(b-a)
        ring=np.array([u*np.cos(phi)+v*np.sin(phi) for phi in np.arange(6)*np.pi/3])
        lo,hi=a+ring*r,b+ring*r*end_scale
        col=np.array([.119,.073,.042])
        for i in range(6):
            k=(i+1)%6
            tri(lo[i],lo[k],hi[i],col)
            tri(lo[k],hi[k],hi[i],col)
    def blade(p,axis,length,wide,col):
        u,v,n=plane(axis)
        mid=p+u*.048*length
        a=p-.5*length*n; c=p+.54*length*n
        b=p+wide*length*v; d=p-wide*length*v
        for q,r in ((a,b),(b,c),(c,d),(d,a)):
            tri(q,r,mid,col)
    def blossom(p,axis,r):
        u,v,n=plane(axis)
        petals=4 if role in ("dogwood","pinkdogwood") else 5
        phase=rng.uniform(0,6.283)
        for i in range(petals):
            angle=phase+i*6.283185307/petals
            d=np.cos(angle)*u+np.sin(angle)*v
            e=-np.sin(angle)*u+np.cos(angle)*v
            q=p+.55*r*d+n*.16*r
            a=q-.28*r*e; b=q+.28*r*e
            tip=p+r*d+n*.08*r
            tri(p,a,q,accent*.75);tri(p,q,b,accent*.82)
            tri(q,a,tip,accent);tri(q,tip,b,accent*.94)
    def berry(p,r):
        s=np.eye(3)*r
        for i in (-1,1):
            for j in (-1,1):
                for k in (-1,1):
                    tri(p+s[0]*i,p+s[1]*j,p+s[2]*k,accent*rng.uniform(.75,1.05))
    tree=form in ("tree","spire")
    if tree: limb(up*0.,up*(.97 if form=="spire" else .77),.029)
    for i in range(32 if tree else 28):
        phi=i*2.399963+rng.uniform(-.23,.23)
        direction=np.array([np.cos(phi),0.,np.sin(phi)])
        t=(i+.5)/(32 if tree else 28)
        if form=="spire":
            y=.20+.75*t; spread=.32*(1.-.86*t)*(1.+.13*np.cos(8*np.pi*t))
            base=up*y; end=direction*spread+up*(y+.05); mid=(base+end)*.5
        elif form=="tree":
            y=.42+.42*t; spread=(.29+.09*np.sin(np.pi*t))*rng.uniform(.82,1.16)
            base=up*(y-.24); end=direction*spread+up*y; mid=base+(end-base)*.51
        elif form=="arch":
            spread=rng.uniform(.29,.43); y=rng.uniform(.45,.73)
            base=up*0.; end=direction*spread+up*y; mid=direction*spread*.44+up*(y+.12)
        elif form=="grass":
            base=up*.025
            end=direction*rng.uniform(.19,.39)+up*rng.uniform(.55,.91)
            mid=end*.62+up*.08
        elif form=="cane":
            spread=rng.uniform(.18,.28); y=rng.uniform(.41,.89)
            base=direction*.045; end=direction*spread+up*y; mid=base+(end-base)*.62
        else:
            spread=rng.uniform(.27,.42)*np.sin(np.pi*(.20+.32*t)); y=.29+.49*t
            base=up*.04; end=direction*spread+up*y; mid=base+(end-base)*.56
        limb(base,mid,.011 if tree else .004 if form=="grass" else .007)
        limb(mid,end,.005 if form=="grass" else .006,end_scale=.27)
        if form=="grass":
            for k in range(5):
                blade(end+up*(k*.022),up,.15,.12,accent*(.81+.035*k))
        for j in range(16 if tree else 15):
            f=rng.uniform(.38,1.02)
            p=mid+(end-mid)*f+rng.uniform(-1,1,3)*([.042,.029,.042] if form=="spire" else [.063,.045,.063])
            axis=rng.uniform(-1,1,3)+direction*.22
            size=rng.uniform(.041,.084)*(1.25 if role=="holly" else 1.)
            blade(p,axis,size*(2. if form=="grass" else 1.),.07 if form=="grass" else .085 if form=="spire" else .14 if form=="cane" else .25,
                  leaf*rng.uniform(.68,1.35))
            if rng.random()<density and form!="grass":
                where=p+up*.026
                if role in ("firethorn","nandina","holly"):
                    for _ in range(3): berry(where+rng.uniform(-.013,.013,3),rng.uniform(.0035,.006))
                else: blossom(where,up+rng.uniform(-.55,.55,3),
                    rng.uniform(.018,.028) if role=="dogwood" else rng.uniform(.010,.017))
    verts=np.array(points,dtype=np.float32)
    if not 0<len(verts)<31000 or verts[:,1].min()<-.05:
        raise ValueError(f"Invalid scenery mesh for {role}")
    return (verts,np.array(normals,np.float32),np.array(colors,np.float32),
            np.zeros((len(verts),2),np.float32),np.arange(len(verts),dtype=np.uint16).reshape(-1,3))


def build_assets(folder, roles=None):
    folder.mkdir(parents=True,exist_ok=True)
    out=[]
    for role in (roles or (r for r in SPECIES if r not in FRONT_SPECIES)):
        geom=foliage(role)
        path=folder/(role+"_"+REVISION+".glb")
        glb(path,geom)
        out.append({"role":role,"file":path.name,
                    "sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                    "source_url":"https://github.com/eparish1/ai-golfer",
                    "license":"Original project-generated geometry and color",
                    "asset_revision":REVISION,"flower_mesh":True,"generate_lods":True,
                    "triangle_count":len(geom[-1])})
    return out
