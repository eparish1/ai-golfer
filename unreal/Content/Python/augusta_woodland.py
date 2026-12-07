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
