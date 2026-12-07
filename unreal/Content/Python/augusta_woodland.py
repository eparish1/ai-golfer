"""Art direction for synthetic woodland, never for mapped specimen trees."""
import hashlib


def pine_dominant(records):
    """Keep placements and all mapped species; retain a quarter of synthetic broadleaf."""
    for tree in records:
        if tree.get("source")=="procedural_woodland" and tree.get("role")=="broadleaf":
            x,y=tree["location_cm"][:2]
            cell=f"{round(x)}:{round(y)}".encode("ascii")
            if hashlib.blake2s(cell,digest_size=1).digest()[0]>=64:
                yield dict(tree,role="pine")
                continue
        yield tree


def _field(*values):
    cell=":".join(map(str,values)).encode("ascii")
    return int.from_bytes(hashlib.blake2s(cell,digest_size=2).digest(),"big")/65535.


def _ease(t):
    t=min(1.,max(0.,t))
    return t*t*(3.-2.*t)


def pine_height_cm(tree, mixed_age=False):
    """Break the even raised roof over synthetic woodland, not real trees."""
    import math
    base=max(1450.,min(2900.,float(tree["height_cm"])*1.18+675.))
    if not mixed_age or tree.get("source")!="procedural_woodland":
        return base
    x,y=tree["location_cm"][:2]
    # About 24 m of continuity, with a tree-specific contribution to
    # prevent identical heights in the same cluster or visible grid bands.
    gx,gy=x/2400.,y/2400.
    ix,iy=math.floor(gx),math.floor(gy)
    tx,ty=_ease(gx-ix),_ease(gy-iy)
    a=(1.-tx)*_field("stand",ix,iy)+tx*_field("stand",ix+1,iy)
    b=(1.-tx)*_field("stand",ix,iy+1)+tx*_field("stand",ix+1,iy+1)
    patch=(1.-ty)*a+ty*b
    local=_field("age",round(x),round(y))
    maturity=.72*patch+.28*local
    scale=.63+.37*_ease((maturity-.22)/.35)
    # No procedural tree becomes larger or costs more screen area.
    return max(1150.,base*scale)
