"""Download selected CC0 Poly Haven photographic material maps; no bulk assets."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.parse

ASSETS = {"grass": "leafy_grass", "sand": "sand_03", "woodland": "forrest_ground_01"}
API = "https://api.polyhaven.com/files/"
LIMIT = 24 * 1024 * 1024


def request(url, limit):
    if urllib.parse.urlparse(url).scheme != "https":
        raise ValueError("Expected HTTPS asset URL")
    req = urllib.request.Request(url, headers={"User-Agent": "AI-Golfer/0.1 local material setup"})
    with urllib.request.urlopen(req, timeout=60) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Asset file exceeds download limit")
    return data


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", type=Path, default=Path("data/materials"))
    a = p.parse_args()
    a.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"source": "https://polyhaven.com", "license": "CC0",
                "credit": "Powered by Poly Haven", "files": {}}
    for label, slug in ASSETS.items():
        files = json.loads(request(API + slug, 2 * 1024 * 1024))
        for kind, key in [("diff", "diff"), ("normal", "nor_gl"), ("rough", "rough")]:
            variants = files.get(key, {}).get("2k", {})
            ext = next((ext for ext in ("jpg", "png") if ext in variants), None)
            if ext is None:
                raise ValueError(f"No 2k JPG or PNG for {slug}/{key}; inspect {API + slug}")
            entry = variants[ext]
            data = request(entry["url"], LIMIT)
            if entry.get("md5") and hashlib.md5(data).hexdigest() != entry["md5"]:
                raise ValueError("Checksum mismatch for " + slug + " " + key)
            name = f"{label}_{kind}.{ext}"
            (a.output_dir / name).write_bytes(data)
            manifest["files"][name] = {"asset": slug, "url": entry["url"],
                                        "sha256": hashlib.sha256(data).hexdigest()}
            print("Downloaded", name, flush=True)
    (a.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
