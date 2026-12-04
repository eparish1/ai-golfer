"""Find original USGS 3DEP 1 m DEM products; do not download or infer datum."""
import argparse
import json
from pathlib import Path
import urllib.parse
import urllib.request
from rasterio.warp import transform_bounds

API="https://tnmaccess.nationalmap.gov/api/v1/products"
DATASET="Digital Elevation Model (DEM) 1 meter"


def query_url(course):
    g=course["georeference"]
    x,y=g["origin_easting_m"],g["origin_northing_m"]
    w,h=course["width"]*course["spacing_m"],course["depth"]*course["spacing_m"]
    bbox=transform_bounds(g["crs_wkt"],"EPSG:4326",x-w/2,y-h/2,x+w/2,y+h/2)
    params={"datasets":DATASET,"bbox":",".join(f"{v:.8f}" for v in bbox),
            "max":100,"offset":0,"outputFormat":"JSON"}
    return API+"?"+urllib.parse.urlencode(params),bbox


def candidates(response):
    if response.get("errors"):
        raise ValueError("USGS catalog returned errors: "+str(response["errors"]))
    items=response.get("items")
    if not isinstance(items,list):
        raise ValueError("Unexpected USGS catalog response")
    total=response.get("total",len(items))
    if int(total)>len(items):
        raise ValueError("Catalog response is truncated; narrow bounds or inspect TNM Downloader")
    result=[]
    seen=set()
    for item in items:
        url=item.get("downloadURL")
        if not url or urllib.parse.urlparse(url).scheme!="https":
            continue
        if not urllib.parse.urlparse(url).path.lower().endswith((".tif",".tiff")) or url in seen:
            continue
        seen.add(url)
        result.append({"title":item.get("title"),"download_url":url,
            "source_id":item.get("sourceId"),"publication_date":item.get("publicationDate"),
            "last_updated":item.get("lastUpdated"),"size_bytes":item.get("sizeInBytes"),
            "bounding_box":item.get("boundingBox"),"metadata_url":item.get("metaUrl"),
            "source_dataset":DATASET})
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--course",type=Path,default=Path("data/hole12/course.json"))
    p.add_argument("--output",type=Path,default=Path("data/hole12/lidar-candidates.json"))
    p.add_argument("--catalog-json",type=Path,help="Use a previously saved TNM response")
    a=p.parse_args()
    url,bbox=query_url(json.loads(a.course.read_text()))
    if a.catalog_json:
        raw=json.loads(a.catalog_json.read_text())
    else:
        req=urllib.request.Request(url,headers={"User-Agent":"AI-Golfer terrain research"})
        with urllib.request.urlopen(req,timeout=45) as response:
            payload=response.read(8*1024*1024+1)
        if len(payload)>8*1024*1024:
            raise ValueError("Oversized USGS catalog response")
        raw=json.loads(payload)
    result={"query":url,"bounds_wgs84":bbox,"products":candidates(raw),
        "limitations":"Catalog candidates only. Verify coverage, common survey/project and vertical datum before downloading or mosaicking."}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
