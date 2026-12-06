"""Make two compact needled branch sprites from Poly Haven Pine Tree 01 CC0 maps."""
import argparse
import math
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageEnhance, ImageChops
import numpy as np
from scipy.ndimage import label, binary_dilation

SOURCE_POLYS=(
    [(3,31),(224,12),(246,150),(224,300),(176,421),(155,452),(73,457),(23,418),(4,289)],
    [(655,420),(699,381),(775,343),(892,321),(1003,338),(1014,445),(963,534),(736,537),(636,494)],
)

def prepare(raw, polygon, rotation):
    mask=Image.new("L",raw.size)
    ImageDraw.Draw(mask).polygon(polygon, fill=255)
    layer=raw.copy()
    layer.putalpha(ImageChops.multiply(raw.getchannel("A"),mask))
    layer=layer.rotate(rotation, resample=Image.Resampling.BICUBIC, expand=True)
    layer=layer.crop(layer.getbbox())
    a=np.asarray(layer.getchannel("A"))
    marked,count=label(a>28,structure=np.ones((3,3),dtype=bool))
    if not count:
        raise ValueError("No foreground twig in the source atlas")
    largest=1+int(np.argmax(np.bincount(marked.ravel())[1:]))
    keep=binary_dilation(marked==largest,iterations=2)
    layer.putalpha(Image.fromarray(np.where(keep,a,0).astype(np.uint8)))
    return layer.crop(layer.getbbox())

def paste_sprite(layer, sprig, base, angle, scale, tone):
    # Transform the photo around its stem; recentering the cropped image
    # after rotation would make the sprayed branch appear to float.
    sw,sh=sprig.size
    ox,oy=sw*.49,sh*.97
    bx,by=base
    rad=math.radians(angle)
    c,s=math.cos(rad)/scale,math.sin(rad)/scale
    tone_image=Image.merge("RGBA",(*ImageEnhance.Color(sprig.convert("RGB")).enhance(tone).split(),sprig.getchannel("A")))
    warped=tone_image.transform(layer.size,Image.Transform.AFFINE,
        (c,-s,ox-c*bx+s*by,s,c,oy-s*bx-c*by),Image.Resampling.BICUBIC)
    layer.alpha_composite(warped)

def build(source,out):
    im=Image.open(source/"twig_diff.jpg").convert("RGBA")
    im.putalpha(Image.open(source/"twig_alpha.png").convert("L"))
    if im.size!=(1024,1024):
        raise ValueError("Expected the pinned 1K Pine Tree 01 twig atlas")
    sprites=[prepare(im,p,r) for p,r in zip(SOURCE_POLYS,(0,90))]
    atlas=Image.new("RGBA",(1024,512))
    for index,params in enumerate((
        ((256,466,0,.72),(244,425,-42,.58),(257,417,47,.54),(247,377,-29,.44),(252,362,29,.48),(245,332,-12,.46),(255,327,15,.48)),
        ((253,475,-12,.58),(261,467,49,.50),(247,445,-62,.62),(256,416,37,.53),(250,402,-37,.51),(255,376,16,.56),(252,368,-5,.63)),
    )):
        layer=Image.new("RGBA",(512,512))
        rng=random.Random(2093+index)
        for j,(x,y,angle,scale) in enumerate(params):
            paste_sprite(layer,sprites[(j+index)%2],(x,y),angle,scale,.78+.14*rng.random())
        # Dilate RGB under transparent edges without adding opacity. This
        # prevents dark halos on the leaf outline after texture filtering.
        from PIL import ImageFilter
        a=layer.getchannel("A")
        dilated=layer.filter(ImageFilter.MaxFilter(3))
        flat=Image.new("RGBA",layer.size,(40,58,31,255))
        flat.alpha_composite(dilated)
        flat.alpha_composite(layer)
        flat.putalpha(a)
        atlas.paste(flat,(index*512,0))
    out.mkdir(parents=True,exist_ok=True)
    rgba=np.asarray(atlas).copy()
    rgba[:,:,:3]=np.clip(rgba[:,:,:3]*np.array([.90,1.08,.82]),0,255).astype(np.uint8)
    Image.fromarray(rgba).quantize(colors=256,method=Image.Quantize.FASTOCTREE,dither=Image.Dither.NONE).save(out/"pine.png",optimize=True)
    bark=Image.open(source/"bark_diff.jpg").convert("RGB").resize((512,512),Image.Resampling.LANCZOS)
    bark.save(out/"bark.jpg",quality=83,optimize=True)

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source",type=Path)
    cli.add_argument("--output",type=Path,default=Path("assets/vegetation/augusta_pines"))
    a=cli.parse_args()
    build(a.source,a.output)
