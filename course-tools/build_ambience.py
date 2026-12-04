"""Deterministic synthesized ambience; not field recordings."""
import argparse
import hashlib
import json
from pathlib import Path
import wave
import numpy as np


def loop(seed,kind,seconds=24,rate=24000):
    rng=np.random.default_rng(seed)
    n=int(seconds*rate)
    if n<rate or rate<8000:
        raise ValueError("Invalid audio length or sample rate")
    f=np.fft.rfftfreq(n,1/rate)
    def noise(low,high,slope):
        spectrum=np.fft.rfft(rng.standard_normal(n))
        weight=(f/(f+low))**2/(1+(f/high)**4)/(1+f/low)**slope
        x=np.fft.irfft(spectrum*weight,n)
        return x/max(1e-12,np.std(x))
    if kind=="wind":
        carrier=.75*noise(85,950,.8)+.25*noise(350,2400,.3)
        gust=noise(.08,.7,.4)
        x=carrier*(.6+.23*np.tanh(gust))
    elif kind=="creek":
        x=.52*noise(250,1900,.3)+.28*noise(900,5200,.1)+.20*noise(80,500,.4)
        x*=.75+.15*np.tanh(noise(1.8,13,.2))
    else:
        raise ValueError("Unknown ambience kind")
    x=np.tanh(x*.28)
    x-=x.mean()
    return np.rint(np.clip(x,-.9,.9)*32767).astype("<i2")


def build(out):
    out.mkdir(parents=True,exist_ok=True)
    assets={}
    for kind,seed in (("wind",1221),("creek",1222)):
        path=out/(kind+".wav")
        with wave.open(str(path),"wb") as w:
            w.setparams((1,2,24000,0,"NONE","not compressed"))
            w.writeframes(loop(seed,kind).tobytes())
        assets[kind]={"file":path.name,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),
                      "source":"Original deterministic noise synthesis; not recorded Augusta audio"}
    (out/"ambience.json").write_text(json.dumps({"schema_version":1,"assets":assets},indent=2)+"\n")
    return assets


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir",type=Path,default=Path("data/ambience"))
    a=p.parse_args()
    print(json.dumps(build(a.output_dir),indent=2))
