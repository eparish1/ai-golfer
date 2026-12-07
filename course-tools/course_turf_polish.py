"""Offline color polish for the full Augusta course and Pebble's existing turf weights."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from build_tea_olive_turf import digest, ease, project_route, texture_noise
from surface_palette import PALETTE

AUGUSTA = {"augusta-front-nine", "augusta-back-nine"}
FOLDER = "course-turf-polish-v1"


def mowing(layout, shape):
    """Feathered route ownership prevents stripes slicing through adjacent holes."""
    h, w = shape
    width, depth = [n / 100 for n in layout["surface_extent_cm"]]
    xs = (np.arange(w, dtype=np.float32) + .5) * width / w - width / 2
    ys = (np.arange(h, dtype=np.float32) + .5) * depth / h - depth / 2
    closest = np.full(shape, 1e5, dtype=np.float32)
    second = closest.copy()
    stripes = np.zeros(shape, dtype=np.float32)
    for hole in layout.get("holes", []):
        route = np.asarray(hole["centerline_cm"], dtype=np.float32)[:, :2] / 100
        xi = np.flatnonzero((xs >= route[:, 0].min()-90) & (xs <= route[:, 0].max()+90))
        yi = np.flatnonzero((ys >= route[:, 1].min()-90) & (ys <= route[:, 1].max()+90))
        if xi.size < 2 or yi.size < 2:
            continue
        sl = np.s_[yi[0]:yi[-1]+1, xi[0]:xi[-1]+1]
        distance, along, cross = project_route(*np.meshgrid(xs[xi], ys[yi]), route)
        better = distance < closest[sl]
        second[sl] = np.where(better, closest[sl], np.minimum(second[sl], distance))
        closest[sl] = np.minimum(distance, closest[sl])
        # Shallow diagonal mowing, following the hole around doglegs.
        wave = np.tanh(1.35*np.sin(2*np.pi*(along + .10*np.abs(cross))/24.))
        np.copyto(stripes[sl], wave, where=better)
    return stripes * ease((70-closest)/25) * ease((second-closest)/10)


def variation(layout, shape):
    width, depth = [n/100 for n in layout["surface_extent_cm"]]
    mpp = .5*(width/shape[1] + depth/shape[0])
    broad = texture_noise(shape, mpp, 29., 4721)
    tufts = texture_noise(shape, mpp, 6., 4722)
    return broad, tufts


def augusta_albedo(layout, colors, detail):
    # Feather only display colors with area-preserving filters; sharp lie maps,
    # bunker lips, cart paths, water and play data are deliberately untouched.
    from pebble_visual_ground import blur_axis
    h, w = colors.shape[:2]
    width, depth = [n/100 for n in layout["surface_extent_cm"]]
    broad, tufts = variation(layout, (h,w))
    stripes = mowing(layout, (h,w))
    roles = ("rough", "fairway", "tee", "green")
    def match(role):
        return np.all(colors == PALETTE[role], axis=-1)
    plain = {role: match(role) for role in roles}
    playable = np.logical_or.reduce(list(plain.values())) & (detail[...,0] == 0) & (detail[...,2] == 0)
    blended = np.zeros_like(colors, dtype=np.float32)
    total = np.zeros((h,w), dtype=np.float32)
    # Preserve the existing Augusta look, with less separation at the mowing
    # line and warmer rough. The green gets less variation than taller turf.
    tints = ((78,107,46),(102,144,62),(108,151,64),(117,159,68))
    for role, tint in zip(roles,tints):
        soft = blur_axis(blur_axis(plain[role].astype(np.float32), .70*w/width, 1), .70*h/depth,0)
        gain = {
            "rough": 1+.065*broad+.045*tufts,
            "fairway": 1+.066*stripes+.031*broad+.018*tufts,
            "tee": 1+.035*broad+.017*tufts,
            "green": 1+.026*broad+.010*tufts,
        }[role]
        blended += (soft*gain)[...,None]*np.array(tint, dtype=np.float32)
        total += soft
    result = colors.copy()
    result[playable] = np.uint8(np.rint(np.clip(blended[playable]/total[playable,None],0,255)))
    return result


def build_augusta(manifest):
    manifest = Path(manifest).resolve()
    layout = json.loads(manifest.read_text())
    if layout.get("schema_version") != 1 or layout.get("course_id") not in AUGUSTA:
        raise ValueError("Expected an Augusta nine-hole export")
    source = manifest.parent / layout["surface_texture"]
    details = manifest.parent / "mask_detail.png"
    identity = {"version":1,"manifest_sha256":digest(manifest),"source_sha256":digest(source),
                "detail_sha256":digest(details)}
    out = manifest.parent/FOLDER
    out.mkdir(exist_ok=True)
    image, meta = out/"albedo.png", out/"manifest.json"
    if image.is_file() and meta.is_file():
        old = json.loads(meta.read_text())
        if all(old.get(k)==v for k,v in identity.items()) and old.get("albedo_sha256")==digest(image):
            return old
    with Image.open(source) as raw, Image.open(details) as mask:
        if raw.size != mask.size or raw.width*raw.height > 32_000_000:
            raise ValueError("Invalid dimensions for the Augusta albedo bake")
        colors = np.asarray(raw.convert("RGB"))
        output = augusta_albedo(layout, colors, np.asarray(mask.convert("RGB")))
    pending = out/"albedo.tmp.png"
    Image.fromarray(output).save(pending)
    pending.replace(image)
    info = {**identity,"size":[output.shape[1],output.shape[0]],
            "albedo_sha256":digest(image),"changed":int(np.count_nonzero(np.any(colors!=output,axis=-1)))}
    pending = out/"manifest.tmp"
    pending.write_text(json.dumps(info, indent=2)+"\n")
    pending.replace(meta)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    print(json.dumps(build_augusta(parser.parse_args().manifest), indent=2))
