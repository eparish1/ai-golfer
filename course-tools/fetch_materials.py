"""Download selected CC0 Poly Haven photographic material maps; no bulk assets."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.parse
import urllib.error
import time

ASSETS = {"grass": "leafy_grass", "sand": "sand_03", "woodland": "forrest_ground_01"}
API = "https://api.polyhaven.com/files/"
LIMIT = 96 * 1024 * 1024


def request(url, limit):
    if urllib.parse.urlparse(url).scheme != "https":
        raise ValueError("Expected HTTPS asset URL")
    req = urllib.request.Request(url, headers={"User-Agent": "AI-Golfer/0.1 local material setup"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as response:
                data = response.read(limit + 1)
            break
        except (urllib.error.URLError, TimeoutError) as exc:
            retryable = not isinstance(exc, urllib.error.HTTPError) or exc.code in (408,429,500,502,503,504)
            if not retryable or attempt == 2:
                raise
            time.sleep(2**attempt)
    if len(data) > limit:
        raise ValueError("Asset file exceeds download limit")
    return data


MAP_KEYS = {
    "diff": ("Diffuse", "diff", "diffuse", "Color", "col"),
    "normal": ("nor_gl",),
    "rough": ("Rough", "rough", "Roughness", "roughness"),
}


def select_map(files, kind, resolutions=("2k", "1k")):
    for resolution in resolutions:
        for key in MAP_KEYS[kind]:
            variants = files.get(key, {}).get(resolution, {})
            for ext in ("jpg", "png"):
                entry = variants.get(ext)
                if isinstance(entry, dict) and entry.get("url"):
                    return entry, ext, resolution
    raise ValueError(f"No supported {resolutions} JPG/PNG for {kind}; available maps: {list(files)}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output-dir", type=Path, default=Path("data/materials"))
    p.add_argument("--stone",action="store_true",help="Include CC0 Rustic Stone Wall 02 masonry maps")
    p.add_argument("--visual",action="store_true",help="Require 4K source maps for the visual upgrade")
    a = p.parse_args()
    a.output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {"source": "https://polyhaven.com", "license": "CC0",
                "credit": "Powered by Poly Haven", "files": {}}
    selected=dict(ASSETS)
    if a.visual:
        selected["woodland"]="forrest_ground_03"
    if a.stone:
        selected["stone"]="rustic_stone_wall_02"
    for label, slug in selected.items():
        files = json.loads(request(API + slug, 2 * 1024 * 1024))
        for kind in MAP_KEYS:
            try:
                entry, ext, resolution = select_map(files, kind, ("4k",) if a.visual else ("2k","1k"))
            except ValueError as exc:
                raise ValueError(f"{slug}: {exc}; inspect {API + slug}") from exc
            name = f"{label}_{kind}.{ext}"
            existing = a.output_dir / name
            if existing.is_file() and entry.get("md5") and hashlib.md5(existing.read_bytes()).hexdigest() == entry["md5"]:
                data = existing.read_bytes()
            else:
                data = request(entry["url"], LIMIT)
            if entry.get("md5") and hashlib.md5(data).hexdigest() != entry["md5"]:
                raise ValueError("Checksum mismatch for " + slug + " " + kind)
            destination = a.output_dir / name
            temporary = destination.with_suffix(".partial")
            temporary.write_bytes(data)
            temporary.replace(destination)
            # Runtime prefers JPG, so remove any stale alternate format.
            other = destination.with_suffix(".png" if ext == "jpg" else ".jpg")
            other.unlink(missing_ok=True)
            manifest["files"][name] = {"asset": slug, "url": entry["url"],
                                        "sha256": hashlib.sha256(data).hexdigest(),
                                        "resolution": resolution}
            print("Downloaded", name, resolution, flush=True)
    (a.output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
