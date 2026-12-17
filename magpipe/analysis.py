"""Step 5 - compare products, derive anomaly rasters (GeoTIFF) and anomaly polygons (GeoPackage)."""
import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import shapes
from rasterio.transform import xy
from scipy import ndimage
from shapely.geometry import shape

from .utils import log, make_grid, read_on_grid, write_geotiff


def load_stack(cfg, processed):
    first = next(iter(processed.values()))
    grid = make_grid(first, cfg.max_analysis_pixels)
    if grid["factor"] > 1.01:
        log.info("Analysis grid decimated by x%.2f to %dx%d px", grid["factor"], grid["width"], grid["height"])
    stack = {k: read_on_grid(p, grid) for k, p in processed.items()}
    return stack, grid


def pct_rank(a):
    """Map values to 0-1 percentile rank (fast, quantile-lookup based)."""
    v = a[np.isfinite(a)]
    q = np.percentile(v, np.linspace(0, 100, 1001))
    out = np.interp(a, q, np.linspace(0, 1, 1001)).astype("float32")
    out[~np.isfinite(a)] = np.nan
    return out


def hillshade(z, azimuth=315.0, altitude=40.0):
    """Standard hillshade; `z` must already be scaled to pixel-like units."""
    z = np.where(np.isfinite(z), z, np.nanmean(z))
    gy, gx = np.gradient(z)
    gy = -gy                                           # rows increase southward
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(gy, -gx)
    az = np.radians(360.0 - azimuth + 90.0)
    alt = np.radians(altitude)
    shade = np.sin(alt) * np.cos(slope) + np.cos(alt) * np.sin(slope) * np.cos(az - aspect)
    return np.clip(shade, 0, 1).astype("float32")


def _zonal_mean(arr, labels, idx):
    ok = np.isfinite(arr)
    s = ndimage.sum(np.where(ok, arr, 0.0), labels, idx)
    n = ndimage.sum(ok, labels, idx)
    return np.where(n > 0, s / np.maximum(n, 1), np.nan)


def _zonal_max(arr, labels, idx):
    out = ndimage.maximum(np.where(np.isfinite(arr), arr, -np.inf), labels, idx)
    return np.where(np.isfinite(out), out, np.nan)


def correlations(stack, cfg, n=400_000):
    keys = list(stack)
    mat = np.vstack([stack[k].ravel() for k in keys]).T
    ok = np.isfinite(mat).all(axis=1)
    mat = mat[ok]
    if len(mat) > n:
        mat = mat[np.random.default_rng(1).choice(len(mat), n, replace=False)]
    df = pd.DataFrame(mat, columns=keys)
    pear, spear = df.corr(), df.corr(method="spearman")
    pear.to_csv(cfg.tables_dir / "correlation_pearson.csv")
    spear.to_csv(cfg.tables_dir / "correlation_spearman.csv")
    log.info("Correlation matrix computed on %d common valid pixels", len(df))
    return pear, spear


def run_analysis(cfg, processed):
    stack, grid = load_stack(cfg, processed)
    tr, crs, pix = grid["transform"], grid["crs"], grid["pixel"]
    out = {}

    # -- summary statistics of the clipped / reprojected products --------------------------------
    rows = []
    for k, a in stack.items():
        v = a[np.isfinite(a)]
        rows.append(dict(product=k, n_valid=v.size, min=v.min(), p02=np.percentile(v, 2), median=np.median(v),
                         mean=v.mean(), p98=np.percentile(v, 98), max=v.max(), std=v.std()))
    pd.DataFrame(rows).to_csv(cfg.tables_dir / "processed_summary_stats.csv", index=False)

    # -- product comparison ---------------------------------------------------------------------
    if len(stack) > 1:
        correlations(stack, cfg)

    # -- composite anomaly score -------------------------------------------------------------------
    comps = {k: m for k, m in cfg.anomaly_components.items() if k in stack}
    if not comps:
        log.warning("None of the anomaly components %s are available - skipping anomaly analysis",
                    list(cfg.anomaly_components))
        return out
    total = np.zeros(next(iter(stack.values())).shape, dtype="float32")
    count = np.zeros_like(total)
    for k, mode in comps.items():
        a = np.abs(stack[k]) if mode == "abs" else stack[k]
        r = pct_rank(a)
        ok = np.isfinite(r)
        total[ok] += r[ok]
        count[ok] += 1
    score = np.where(count > 0, total / np.maximum(count, 1), np.nan).astype("float32")
    if cfg.edge_buffer_px > 0:           # derivative products are unreliable right next to nodata
        inner = ndimage.binary_erosion(np.isfinite(score), np.ones((3, 3)), iterations=cfg.edge_buffer_px)
        score[~inner] = np.nan
    log.info("Anomaly score built from: %s", ", ".join(comps))
    write_geotiff(cfg.geotiff_dir / "anomaly_score.tif", score, tr, crs, tags=dict(components=",".join(comps)))

    sv = score[np.isfinite(score)]
    t1, t2, t3 = np.percentile(sv, cfg.class_percentiles)
    cls = np.zeros(score.shape, dtype="uint8")
    ok = np.isfinite(score)
    cls[ok] = 1
    cls[ok & (score >= t1)] = 2
    cls[ok & (score >= t2)] = 3
    cls[ok & (score >= t3)] = 4
    write_geotiff(cfg.geotiff_dir / "anomaly_class.tif", cls, tr, crs, nodata=0, dtype="uint8",
                  tags=dict(classes="1 low, 2 moderate, 3 high, 4 very high",
                            thresholds=f"{t1:.3f},{t2:.3f},{t3:.3f}"))
    out["thresholds"] = (t1, t2, t3)

    # -- tilt zero-crossing edges (approximate source boundaries) -----------------------------------
    if "TILT" in stack:
        tl = stack["TILT"]
        ok_t = np.isfinite(tl)
        if cfg.edge_smooth_px > 0:       # NaN-aware Gaussian smoothing to suppress noise-driven sign flips
            w0 = ndimage.gaussian_filter(ok_t.astype("float32"), cfg.edge_smooth_px)
            tl = ndimage.gaussian_filter(np.where(ok_t, tl, 0).astype("float32"), cfg.edge_smooth_px) / np.maximum(w0, 1e-6)
        s = tl > 0
        e = np.zeros(s.shape, dtype=bool)
        e[:, :-1] |= (s[:, :-1] != s[:, 1:]) & ok_t[:, :-1] & ok_t[:, 1:]
        e[:-1, :] |= (s[:-1, :] != s[1:, :]) & ok_t[:-1, :] & ok_t[1:, :]
        e &= np.nan_to_num(score, nan=0) >= cfg.edge_min_score
        edges = np.where(ok_t, e, 255).astype("uint8")
        write_geotiff(cfg.geotiff_dir / "tilt_zero_crossings.tif", edges, tr, crs, nodata=255, dtype="uint8",
                      tags=dict(description="1 = tilt zero-crossing inside above-median anomaly score"))

    # -- local texture / roughness of the TMI (noise & heterogeneity indicator) -------------------------
    base = "TMI_IGRF" if "TMI_IGRF" in stack else next(iter(stack))
    win = max(3, int(round(cfg.texture_window_m / pix)) | 1)
    z = stack[base]
    okz = np.isfinite(z).astype("float32")
    z0 = np.where(np.isfinite(z), z - np.nanmean(z), 0).astype("float32")
    n = ndimage.uniform_filter(okz, win)
    m1 = ndimage.uniform_filter(z0, win) / np.maximum(n, 1e-6)
    m2 = ndimage.uniform_filter(z0 * z0, win) / np.maximum(n, 1e-6)
    local_std = np.sqrt(np.maximum(m2 - m1 ** 2, 0)).astype("float32")
    local_std[~np.isfinite(z)] = np.nan
    write_geotiff(cfg.geotiff_dir / f"{base.lower()}_local_std.tif", local_std, tr, crs,
                  tags=dict(window_pixels=win, window_m=win * pix))

    # -- shaded relief of the TMI ------------------------------------------------------------------
    lo, hi = np.nanpercentile(z, [2, 98])
    zs = (np.clip(z, lo, hi) - lo) / max(hi - lo, 1e-9) * 30.0
    write_geotiff(cfg.geotiff_dir / f"{base.lower()}_hillshade.tif", hillshade(zs), tr, crs)

    # -- anomaly polygons ---------------------------------------------------------------------------
    high = cls == 4
    high = ndimage.binary_opening(ndimage.binary_closing(high, np.ones((3, 3))), np.ones((3, 3)))   # remove speckle
    lab, nlab = ndimage.label(high, structure=np.ones((3, 3)))
    if nlab:
        idx = np.arange(1, nlab + 1)
        sizes = ndimage.sum(high, lab, idx)
        min_px = max(1, int(np.ceil(cfg.min_anomaly_area_m2 / (pix * pix))))
        keep = idx[sizes >= min_px]
        remap = np.zeros(nlab + 1, dtype="int32")
        remap[keep] = np.arange(1, len(keep) + 1)
        lab = remap[lab]
        nlab = len(keep)
    polys = None
    if nlab:
        idx = np.arange(1, nlab + 1)
        geoms = {int(v): shape(g) for g, v in shapes(lab, mask=lab > 0, transform=tr, connectivity=8)}
        # shapes() may return several rings for one label; merge by label
        recs = {}
        for v, g in geoms.items():
            recs.setdefault(v, []).append(g)
        from shapely.ops import unary_union
        gdf = gpd.GeoDataFrame({"label": list(recs)}, geometry=[unary_union(g) for g in recs.values()], crs=crs)
        gdf["geometry"] = gdf.geometry.simplify(pix * 0.75, preserve_topology=True)   # smoother outlines
        gdf = gdf.set_index("label").loc[idx].reset_index()
        gdf["area_km2"] = (ndimage.sum(lab > 0, lab, idx) * pix * pix / 1e6).round(3)
        gdf["mean_score"] = _zonal_mean(score, lab, idx).round(3)
        for k in ("AS", "RTP_HGM", "RTP_1VD", base):
            if k in stack and k != "RTP_1VD":
                gdf[f"max_{k}"] = _zonal_max(stack[k], lab, idx)
                gdf[f"mean_{k}"] = _zonal_mean(stack[k], lab, idx)
        if "RTP_1VD" in stack:
            gdf["max_abs_RTP_1VD"] = _zonal_max(np.abs(stack["RTP_1VD"]), lab, idx)
        sort_col = "max_AS" if "max_AS" in gdf else "mean_score"
        gdf = gdf.sort_values(sort_col, ascending=False).reset_index(drop=True)
        gdf["rank"] = gdf.index + 1
        gdf["anomaly_id"] = ["A" + str(i) for i in gdf["rank"]]
        cen = gdf.geometry.centroid
        gdf["x"], gdf["y"] = cen.x.round(1), cen.y.round(1)
        ll = gpd.GeoSeries(cen, crs=crs).to_crs("EPSG:4326")
        gdf["lon"], gdf["lat"] = ll.x.round(5), ll.y.round(5)
        gdf.to_file(cfg.vector_dir / "anomaly_polygons.gpkg", layer="anomalies", driver="GPKG")
        gdf.drop(columns="geometry").to_csv(cfg.tables_dir / "anomaly_table.csv", index=False)
        polys = gdf
        log.info("%d anomaly polygons (>= %.2f km2) written", len(gdf), cfg.min_anomaly_area_m2 / 1e6)
    else:
        log.warning("No very-high anomalies larger than the minimum area were found")
    out["polygons"] = polys
    return out
