"""Shared helpers: logging, GeoTIFF writing, decimated / aligned raster reading."""
import logging
import sys
import time
from contextlib import contextmanager

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import Affine
from rasterio.warp import reproject

OUT_NODATA = -9999.0
log = logging.getLogger("magpipe")


def setup_logging(log_dir):
    log_dir.mkdir(parents=True, exist_ok=True)
    log.setLevel(logging.INFO)
    log.handlers.clear()
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%H:%M:%S")
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    fh = logging.FileHandler(log_dir / "pipeline.log", mode="w", encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(sh)
    log.addHandler(fh)
    return log


@contextmanager
def timed(label):
    t0 = time.time()
    log.info("=== %s : start", label)
    yield
    log.info("=== %s : done in %.1f s", label, time.time() - t0)


def write_geotiff(path, arr, transform, crs, nodata=OUT_NODATA, dtype="float32", overviews=True, tags=None):
    """Write a single-band, tiled, compressed GeoTIFF. NaN / inf in float input become nodata."""
    arr = np.asarray(arr)
    is_float = np.issubdtype(np.dtype(dtype), np.floating)
    if np.issubdtype(arr.dtype, np.floating):
        data = np.where(np.isfinite(arr), arr, nodata).astype(dtype)
    else:
        data = arr.astype(dtype)
    h, w = data.shape
    profile = dict(driver="GTiff", height=h, width=w, count=1, dtype=dtype, crs=crs, transform=transform,
                   nodata=nodata, compress="deflate", predictor=3 if is_float else 2, tiled=True,
                   blockxsize=256, blockysize=256, BIGTIFF="IF_SAFER")
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data, 1)
        if tags:
            dst.update_tags(**{k: str(v) for k, v in tags.items()})
        levels = [f for f in (2, 4, 8, 16, 32) if min(h, w) // f >= 64]
        if overviews and levels:
            dst.build_overviews(levels, Resampling.average)
    return path


def read_sample(src, max_pixels):
    """Decimated (nearest-neighbour) read of band 1 as float32 with NaN for nodata / non-finite."""
    f = max(1.0, (src.width * src.height / max_pixels) ** 0.5)
    nw, nh = int(np.ceil(src.width / f)), int(np.ceil(src.height / f))
    m = src.read(1, out_shape=(nh, nw), resampling=Resampling.nearest, masked=True)
    a = np.ma.filled(m.astype("float32"), np.nan)
    a[~np.isfinite(a)] = np.nan
    return a


def make_grid(path, max_pixels):
    """Describe a (possibly decimated) grid for a raster so that every product can be read on it."""
    with rasterio.open(path) as src:
        w, h, crs, tr = src.width, src.height, src.crs, src.transform
    f = max(1.0, (w * h / max_pixels) ** 0.5)
    nw, nh = int(np.ceil(w / f)), int(np.ceil(h / f))
    tr2 = tr * Affine.scale(w / nw, h / nh)
    return dict(width=nw, height=nh, transform=tr2, crs=crs, factor=f, pixel=abs(tr2.a))


def read_on_grid(path, grid, resampling=None):
    """Read band 1 of `path` resampled onto `grid`; returns float32 with NaN for nodata."""
    with rasterio.open(path) as src:
        dst = np.full((grid["height"], grid["width"]), np.nan, dtype="float32")
        scale = abs(grid["transform"].a) / abs(src.transform.a)
        rs = resampling or (Resampling.average if scale > 1.05 else Resampling.bilinear)
        reproject(source=rasterio.band(src, 1), destination=dst,
                  src_transform=src.transform, src_crs=src.crs or grid["crs"],
                  dst_transform=grid["transform"], dst_crs=grid["crs"],
                  src_nodata=src.nodata, dst_nodata=np.nan, resampling=rs)
    dst[~np.isfinite(dst)] = np.nan
    return dst


def grid_extent(grid):
    """(left, right, bottom, top) for matplotlib imshow."""
    tr = grid["transform"]
    left, top = tr.c, tr.f
    return left, left + tr.a * grid["width"], top + tr.e * grid["height"], top


def tilt_unit(arr):
    """Detect whether tilt values are in radians or degrees."""
    v = np.abs(arr[np.isfinite(arr)])
    if v.size == 0:
        return "unknown"
    m = float(np.nanmax(v))
    if m <= 1.6:
        return "radians"
    if m <= 90.5:
        return "degrees"
    return "unknown"


def unit_for(key, spec, arr):
    if spec["unit"] != "auto":
        return spec["unit"]
    return tilt_unit(arr)
