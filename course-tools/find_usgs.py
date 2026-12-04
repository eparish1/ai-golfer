"""List candidate 3DEP DEMs; does not download or assume full coverage."""
import argparse
import json
import urllib.parse
import urllib.request

API = "https://tnmaccess.nationalmap.gov/api/v1/products"
DATASET = "Digital Elevation Model (DEM) 1 meter"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--bbox", nargs=4, type=float, required=True, metavar=("WEST", "SOUTH", "EAST", "NORTH"))
    a = p.parse_args()
    w, s, e, n = a.bbox
    if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
        p.error("invalid WGS84 bounding box")
    items = []
    while True:
        params = urllib.parse.urlencode({"datasets": DATASET, "bbox": ",".join(map(str,a.bbox)),
                                        "max": 100, "offset": len(items)})
        with urllib.request.urlopen(API + "?" + params, timeout=60) as response:
            result = json.load(response)
        page = result.get("items")
        if not isinstance(page, list):
            raise RuntimeError("Unexpected USGS response")
        if not page:
            break
        items.extend(page)
        if len(items) >= int(result.get("total", len(items))):
            break
    print(json.dumps({"dataset": DATASET, "bbox": a.bbox, "items": items}, indent=2))


if __name__ == "__main__":
    main()
