"""Create seven synthetic Tellus-style magnetic GeoTIFFs so you can test the pipeline before using real data.

    python tools/make_demo_data.py            ->  demo_data/TellusSW_magnetics/
    python run_pipeline.py --input demo_data/TellusSW_magnetics --project-dir demo_run
"""
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin
from scipy import ndimage

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "demo_data" / "TellusSW_magnetics"
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(7)
W, H, CELL = 2400, 1200, 50.0
x0, y0 = 140000.0, 80000.0                 # British National Grid, roughly Cornwall
tr = from_origin(x0, y0, CELL, CELL)

yy, xx = np.mgrid[0:H, 0:W]
T = np.zeros((H, W))
for _ in range(45):                         # random buried bodies
    cx, cy = rng.uniform(100, W - 100), rng.uniform(100, H - 100)
    s, a = rng.uniform(10, 45), rng.uniform(-250, 600)
    T += a * np.exp(-(((xx - cx) ** 2) + ((yy - cy) ** 2)) / (2 * s ** 2))
T += ndimage.gaussian_filter(rng.normal(0, 1, (H, W)), 40) * 400 + rng.normal(0, 0.25, (H, W))
T[500:502, 900:902] += 9000                 # a 2x2 spike for the QC to catch

k = 2 * np.pi * np.hypot(*np.meshgrid(np.fft.fftfreq(W, CELL), np.fft.fftfreq(H, CELL)))
vd = np.real(np.fft.ifft2(np.fft.fft2(T) * k))
gy, gx = np.gradient(T, CELL)
hgm = np.hypot(gx, gy)
asig = np.sqrt(hgm ** 2 + vd ** 2)
tilt = np.arctan2(vd, hgm)
psg = ndimage.gaussian_filter(T, 6) * 0.1
pgy, pgx = np.gradient(psg, CELL)
hgpsg = np.hypot(pgx, pgy)

survey = ((xx - W / 2) / (W / 2.1)) ** 2 + ((yy - H / 2) / (H / 2.15)) ** 2 < 1   # irregular footprint
products = {"IGRF": T, "RTP_1VD": vd, "AS": asig, "RTP_HGM": hgm, "PSG": psg, "HGPSG": hgpsg, "TILT": tilt}
for name, arr in products.items():
    a = np.where(survey, arr, -9999).astype("float32")
    with rasterio.open(out / f"M_TMI_{name}_DATA.tif", "w", driver="GTiff", height=H, width=W, count=1, dtype="float32",
                       crs="EPSG:27700", transform=tr, nodata=-9999, compress="deflate", tiled=True) as d:
        d.write(a, 1)
print("Demo data written to", out)
