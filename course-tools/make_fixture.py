"""Build a small deterministic GeoTIFF and pass it through the real exporter."""
from pathlib import Path
import tempfile
import sys
import numpy as np
import rasterio
from rasterio.transform import from_origin
from export_dem import export

with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "fixture.tif"
    z, x = np.indices((9, 9))
    with rasterio.open(path, "w", driver="GTiff", width=9, height=9, count=1,
                       dtype="float32", crs="EPSG:26917",
                       transform=from_origin(400000, 3700000, 2, 2)) as ds:
        ds.write((100 + 0.2*x - 0.1*z).astype("float32"), 1)
    export([path], Path(sys.argv[1]), name="Imported CI fixture",
           vertical_datum="synthetic", spacing=2)
