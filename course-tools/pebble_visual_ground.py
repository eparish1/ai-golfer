"""Generate soft, display-only Pebble Beach turf weights from sharp lie classes."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

from surface_palette import PALETTE

COURSES = {"pebble-front-nine", "pebble-back-nine"}
DIR = "pebble_visual_v2"
TEXTURE = "turf.png"
ROLES = (("fairway", "tee"), ("green",), ("woodland",))
SIGMA_M = (1.25, .67, 1.55)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dimension(metres):
    # Keep the uncompressed weight texture to at most 2048 squared so
    # linear gradients survive mipmapping without block compression.
    return min(2048, max(8, 1 << math.ceil(math.log2(metres / .9))))


def blur_axis(value, sigma_px, axis):
    if sigma_px <= .15:
        return value
    radius = math.ceil(3 * sigma_px)
    distance = np.arange(-radius, radius + 1, dtype=np.float32)
    weights = np.exp(-.5 * (distance / sigma_px) ** 2)
    weights /= weights.sum()
    margins = [(0, 0), (0, 0)]
    margins[axis] = radius, radius
    padded = np.pad(value, margins, mode="edge")
    result = np.zeros_like(value)
    for offset, weight in enumerate(weights):
        if axis == 0:
            result += weight * padded[offset:offset + value.shape[0], :]
        else:
            result += weight * padded[:, offset:offset + value.shape[1]]
    return result


def soften_roles(rgb, width_m, depth_m):
    """Area-rate the one-hot classes, then use metre-scaled edge feathering."""
    height, width, _ = rgb.shape
    cols, rows = min(dimension(width_m), width), min(dimension(depth_m), height)
    cmaps = {role: np.asarray(PALETTE[role], dtype=np.uint8)
              for channel in ROLES for role in channel}
    result = np.empty((3, rows, cols), dtype=np.uint8)
    # Area-average the exact class masks before feathering projected metres.
    for index, (roles,sigma) in enumerate(zip(ROLES,SIGMA_M)):
        classified=np.zeros((height,width),dtype=bool)
        for role in roles:
            r,g,b=cmaps[role]
            classified|=(rgb[...,0]==r)&(rgb[...,1]==g)&(rgb[...,2]==b)
        image=Image.fromarray(classified.astype(np.uint8)*255)
        merged=np.asarray(image.resize((cols,rows),Image.Resampling.BOX),dtype=np.float32)
        blurred=blur_axis(blur_axis(merged,sigma*cols/width_m,1),sigma*rows/depth_m,0)
        result[index]=np.rint(np.clip(blurred,0,255)).astype(np.uint8)
    return result


def build(manifest_path):
    """Write optional material-only weights; leave layout and play data byte-identical."""
    manifest = Path(manifest_path).resolve()
    layout = json.loads(manifest.read_text())
    if layout.get("course_id") not in COURSES or layout.get("schema_version") != 1:
        raise ValueError("Pebble visual ground needs a Pebble Beach landscape export")
    source = (manifest.parent / layout["surface_texture"]).resolve()
    if not source.is_relative_to(manifest.parent):
        raise ValueError("Surface texture is outside the landscape directory")
    width_m, depth_m = (v / 100 for v in layout["surface_extent_cm"])
    if not all(math.isfinite(v) and 1 <= v <= 10000 for v in (width_m, depth_m)):
        raise ValueError("Invalid Pebble visual ground dimensions")
    dest = manifest.parent / DIR
    dest.mkdir(exist_ok=True)
    meta, texture = dest / "manifest.json", dest / TEXTURE
    identity = {"schema_version": 2, "layout_sha256": digest(manifest),
                "surface_sha256": digest(source), "roles": [list(roles) for roles in ROLES],
                "sigma_m": list(SIGMA_M)}
    if meta.is_file() and texture.is_file():
        old = json.loads(meta.read_text())
        if all(old.get(k) == v for k, v in identity.items()) and old.get("texture_sha256") == digest(texture):
            return old
    with Image.open(source) as image:
        if image.mode!="RGB" or not 2<=min(image.size)<=max(image.size)<=8192 or (
                image.width*image.height>32_000_000):
            raise ValueError("Unexpected Pebble surface raster")
        weights=soften_roles(np.asarray(image),width_m,depth_m)
    _,rows,cols=weights.shape
    if layout.get("holes"):
        # Modulate the existing fairway channel instead of adding a sample.
        # Green and woodland weights, and the far texture allocation, are unchanged.
        from course_turf_polish import mowing, variation
        stripe = mowing(layout, (rows,cols))
        broad, tufts = variation(layout, (rows,cols))
        gain = .84 + .13*stripe + .036*broad + .018*tufts
        weights[0] = np.rint(weights[0]*np.clip(gain, .65, 1)).astype(np.uint8)
    tmp=dest/"turf.tmp.png"
    Image.fromarray(weights.transpose(1,2,0)).save(tmp)
    tmp.replace(texture)
    state = {**identity, "texture_sha256": digest(texture), "size": [cols, rows]}
    pending = meta.with_suffix(".tmp")
    pending.write_text(json.dumps(state, indent=2) + "\n")
    pending.replace(meta)
    return state


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    print(json.dumps(build(parser.parse_args().manifest), indent=2))
