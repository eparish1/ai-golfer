"""Download explicitly selected CC0 Poly Haven glTF models for offline preparation."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen

ASSETS={"pine":"pine_tree_01","broadleaf":"tree_small_02"}
AGENT="AI-Golfer-course-tools/1.0 (https://github.com/eparish1/ai-golfer)"
def request(url):
    if not url.startswith(("https://api.polyhaven.com/","https://dl.polyhaven.org/","https://cdn.polyhaven.com/")):
        raise ValueError("Unexpected download host: "+url)
    return urlopen(Request(url,headers={"User-Agent":AGENT}),timeout=120)
def fetch_file(info, path):
    path.parent.mkdir(parents=True,exist_ok=True)
    expected=info.get("md5")
    if path.is_file() and expected and hashlib.md5(path.read_bytes()).hexdigest()==expected:
        return
    temp=path.with_suffix(path.suffix+".part")
    with request(info["url"]) as response, temp.open("wb") as f:
        while chunk:=response.read(1024*1024):
            f.write(chunk)
    if expected and hashlib.md5(temp.read_bytes()).hexdigest()!=expected:
        temp.unlink()
        raise RuntimeError("Checksum mismatch: "+str(path))
    if info.get("size") and temp.stat().st_size!=info["size"]:
        temp.unlink()
        raise RuntimeError("Size mismatch: "+str(path))
    temp.replace(path)
def fetch(role,root,res):
    slug=ASSETS[role]
    out=root/role
    with request("https://api.polyhaven.com/files/"+slug) as response:
        data=json.load(response)
    info=data["gltf"][res]["gltf"]
    path=out/(slug+".gltf")
    fetch_file(info,path)
    for rel,dependency in info.get("include",{}).items():
        dst=(out/rel).resolve()
        if not dst.is_relative_to(out.resolve()):
            raise RuntimeError("Unsafe dependency path "+rel)
        fetch_file(dependency,dst)
    doc=json.loads(path.read_text())
    for entry in doc.get("buffers",[])+doc.get("images",[]):
        uri=entry.get("uri")
        if uri and not uri.startswith("data:"):
            from urllib.parse import unquote
            p=(out/unquote(uri)).resolve()
            if not p.is_relative_to(out.resolve()) or not p.is_file():
                raise RuntimeError("Missing or invalid glTF dependency: "+uri)
    print(f"{role}: {path} (Poly Haven, CC0)",flush=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,default=Path("data/vegetation/source"))
    p.add_argument("--resolution",choices=["1k","2k"],default="1k")
    p.add_argument("--roles",nargs="+",choices=list(ASSETS),default=list(ASSETS))
    a=p.parse_args()
    for role in a.roles:
        fetch(role,a.output,a.resolution)
if __name__=="__main__":
    main()
