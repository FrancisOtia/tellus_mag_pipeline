"""Step 4 - clip every raster to the area of interest (GeoPandas + Rasterio) and reproject to the target CRS."""
from math import ceil, floor

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.crs import CRS
from rasterio.enums import Resampling
from rasterio.features import geometry_mask
from rasterio.warp import calculate_default_transform, reproject, transform_bounds
from rasterio.transform import array_bounds
from rasterio.windows import Window, from_bounds
from shapely.geometry import box

from .utils import log, write_geotiff


def _union(gdf):
    s = gdf.geometry
    return s.union_all() if hasattr(s, "union_all") else s.unary_union


def build_aoi(cfg):
    """Return the AOI as a one-row GeoDataFrame in the target CRS, or None for 'whole survey'."""
    if not cfg.clip_to_aoi:
        return None
    tgt = CRS.from_user_input(cfg.target_crs)
    if cfg.aoi_file:
        gdf = gpd.read_file(cfg.aoi_file)
        if gdf.crs is None:
            log.warning("AOI file has no CRS - assuming EPSG:4326")
            gdf = gdf.set_crs("EPSG:4326")
        return gpd.GeoDataFrame({"name": ["AOI"]}, geometry=[_union(gdf)], crs=gdf.crs).to_crs(tgt)
    if cfg.aoi_bbox_wgs84:
        rect = box(*transform_bounds("EPSG:4326", tgt, *cfg.aoi_bbox_wgs84))  # rectangle in the target CRS
        return gpd.GeoDataFrame({"name": ["AOI"]}, geometry=[rect], crs=tgt)
    return None


def _int_window(win, width, height):
    c0, r0 = max(0, floor(win.col_off)), max(0, floor(win.row_off))
    c1, r1 = min(width, ceil(win.col_off + win.width)), min(height, ceil(win.row_off + win.height))
    if c1 <= c0 or r1 <= r0:
        return None
    return Window(c0, r0, c1 - c0, r1 - r0)


def process_all(cfg, paths):
    aoi = build_aoi(cfg)
    tgt_crs = CRS.from_user_input(cfg.target_crs)
    if aoi is not None:
        cfg.vector_dir.mkdir(parents=True, exist_ok=True)
        aoi.to_file(cfg.vector_dir / "aoi.gpkg", layer="aoi", driver="GPKG")
        log.info("AOI (target CRS) bounds: %s", [round(float(v), 1) for v in aoi.total_bounds])
    else:
        log.info("No AOI - processing the full survey extent")

    grid_cache, outputs, rows = {}, {}, []
    for key, path in paths.items():
        with rasterio.open(path) as src:
            src_crs = src.crs or CRS.from_user_input(cfg.assumed_crs)
            win, geom = Window(0, 0, src.width, src.height), None
            clipped = False
            if aoi is not None:
                geom = aoi.to_crs(src_crs).geometry.iloc[0]
                if not box(*src.bounds).intersects(geom):
                    log.warning("%s: AOI does not overlap the raster - using the full extent", key)
                    geom = None
                else:
                    w = _int_window(from_bounds(*geom.bounds, transform=src.transform), src.width, src.height)
                    if w is not None:
                        win, clipped = w, True
            m = src.read(1, window=win, masked=True)
            arr = np.ma.filled(m.astype("float32"), np.nan)
            arr[~np.isfinite(arr)] = np.nan
            tr = src.window_transform(win)
            if geom is not None:
                inside = geometry_mask([geom], out_shape=arr.shape, transform=tr, invert=True, all_touched=True)
                arr[~inside] = np.nan

        reprojected = False
        if src_crs != tgt_crs or cfg.force_resample or cfg.target_resolution:
            ck = (src_crs.to_wkt(), tuple(tr)[:6], arr.shape)
            if ck not in grid_cache:
                grid_cache[ck] = calculate_default_transform(
                    src_crs, tgt_crs, arr.shape[1], arr.shape[0], *array_bounds(arr.shape[0], arr.shape[1], tr),
                    resolution=cfg.target_resolution)
            dtr, dw, dh = grid_cache[ck]
            dst = np.full((dh, dw), np.nan, dtype="float32")
            reproject(arr, dst, src_transform=tr, src_crs=src_crs, dst_transform=dtr, dst_crs=tgt_crs,
                      src_nodata=np.nan, dst_nodata=np.nan, resampling=Resampling[cfg.resampling])
            arr, tr, reprojected = dst, dtr, True

        out = cfg.clipped_dir / f"{key}_clip.tif"
        write_geotiff(out, arr, tr, tgt_crs, tags=dict(product=key, source_file=path.name,
                                                       clipped=clipped, reprojected=reprojected))
        outputs[key] = out
        rows.append(dict(product=key, source=path.name, source_crs=src_crs.to_string(), target_crs=tgt_crs.to_string(),
                         clipped=clipped, reprojected=reprojected, out_width=arr.shape[1], out_height=arr.shape[0],
                         cell_size=abs(tr.a), valid_pct=round(100 * np.isfinite(arr).mean(), 2), output=out.name))
        log.info("%s: %dx%d px -> %s (clipped=%s, reprojected=%s)", key, arr.shape[1], arr.shape[0], out.name,
                 clipped, reprojected)
    pd.DataFrame(rows).to_csv(cfg.tables_dir / "processing_log.csv", index=False)
    return outputs
