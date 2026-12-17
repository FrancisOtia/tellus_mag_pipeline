"""Steps 2-3 - raster inspection (metadata) and quality control (statistics + rule checks)."""
import json

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import Window
from scipy import ndimage

from .utils import log, read_sample, tilt_unit

STATUS_ORDER = {"PASS": 0, "INFO": 0, "WARN": 1, "FAIL": 2}


def _windows(width, height, size=2048):
    for r in range(0, height, size):
        for c in range(0, width, size):
            yield Window(c, r, min(size, width - c), min(size, height - r))


# ----------------------------------------------------------------------------- inspection
def inspect_raster(key, path):
    with rasterio.open(path) as src:
        crs = src.crs
        b = src.bounds
        try:
            compress = src.profile.get("compress")
        except Exception:
            compress = None
        area = None
        if crs is not None and crs.is_projected:
            area = round(src.width * src.height * abs(src.res[0]) * abs(src.res[1]) / 1e6, 1)
        return dict(
            product=key, file=path.name, size_mb=round(path.stat().st_size / 1e6, 1),
            driver=src.driver, width=src.width, height=src.height, bands=src.count, dtype=src.dtypes[0],
            crs=crs.to_string() if crs else "UNDEFINED", epsg=(crs.to_epsg() if crs else None),
            res_x=src.res[0], res_y=src.res[1],
            left=b.left, bottom=b.bottom, right=b.right, top=b.top, bbox_area_km2=area,
            nodata=src.nodata, overviews=str(src.overviews(1)), block_shape=str(src.block_shapes[0]),
            compression=compress, band_tags=json.dumps(src.tags(1)),
        )


# ----------------------------------------------------------------------------- statistics
def raster_statistics(key, path, spec, cfg):
    """Exact full-resolution statistics computed block by block (low memory)."""
    rng = np.random.default_rng(42)
    with rasterio.open(path) as src:
        sample = read_sample(src, cfg.qc_sample_pixels)
        sv = sample[np.isfinite(sample)]
        if sv.size == 0:
            raise ValueError("raster contains no valid data")
        pcts = np.percentile(sv, [0.1, 1, 2, 5, 25, 50, 75, 95, 98, 99, 99.9])
        median = float(pcts[5])
        mad = float(np.median(np.abs(sv - median)))
        thr = cfg.outlier_mad_k * 1.4826 * mad if mad > 0 else np.inf

        n_total = src.width * src.height
        n_valid = n_nodata = n_nonfinite = n_zero = n_neg = n_out = n_spike = n_spike_eval = 0
        s1 = s2 = 0.0
        vmin, vmax = np.inf, -np.inf
        for w in _windows(src.width, src.height):
            m = src.read(1, window=w, masked=True)
            data = np.ma.getdata(m).astype("float64")
            masked = np.ma.getmaskarray(m)
            finite = np.isfinite(data)
            valid = ~masked & finite
            n_nodata += int(masked.sum())
            n_nonfinite += int((~masked & ~finite).sum())
            v = data[valid]
            if v.size == 0:
                continue
            n_valid += v.size
            d = v - median                       # shifted sums = better numerical stability
            s1 += float(d.sum())
            s2 += float((d * d).sum())
            vmin, vmax = min(vmin, float(v.min())), max(vmax, float(v.max()))
            n_zero += int((v == 0).sum())
            n_neg += int((v < 0).sum())
            if np.isfinite(thr):
                n_out += int((np.abs(v - median) > thr).sum())
            # local spike test: pixel vs the 5x5 median of its neighbourhood (isolated bad values, not geology)
            fill = np.where(valid, data, median)
            resid = fill - ndimage.median_filter(fill, size=5, mode="nearest")
            r = resid[ndimage.binary_erosion(valid, structure=np.ones((5, 5)))]
            if r.size > 100:
                sc = 1.4826 * np.median(np.abs(r - np.median(r)))
                if sc > 0:
                    n_spike += int((np.abs(r) > cfg.spike_k * sc).sum())
                    n_spike_eval += r.size
        mean_shift = s1 / n_valid
        mean = median + mean_shift
        std = float(np.sqrt(max(s2 / n_valid - mean_shift ** 2, 0.0)))
        z = (sv - sv.mean()) / (sv.std() or 1.0)
        stats = dict(
            product=key, n_pixels=n_total, n_valid=n_valid, valid_pct=100 * n_valid / n_total,
            nodata_pct=100 * (n_total - n_valid) / n_total, n_nonfinite=n_nonfinite,
            min=vmin, max=vmax, mean=mean, std=std, median=median, mad=mad,
            p001=pcts[0], p01=pcts[1], p02=pcts[2], p05=pcts[3], p25=pcts[4], p75=pcts[6],
            p95=pcts[7], p98=pcts[8], p99=pcts[9], p999=pcts[10],
            skewness=float((z ** 3).mean()), kurtosis_excess=float((z ** 4).mean() - 3),
            n_zero=n_zero, zero_pct=100 * n_zero / n_valid, n_negative=n_neg, neg_pct=100 * n_neg / n_valid,
            n_outliers=n_out, outlier_pct=100 * n_out / n_valid,
            n_spikes=n_spike, spike_pct=100 * n_spike / max(n_spike_eval, 1),
            unit_detected=tilt_unit(sample) if key == "TILT" else spec["unit"],
        )
        keep = sv if sv.size <= 300_000 else rng.choice(sv, 300_000, replace=False)
    return stats, keep


# ----------------------------------------------------------------------------- rule checks
def rule_checks(key, spec, meta, st, cfg):
    rows = []

    def add(check, status, detail):
        rows.append(dict(product=key, check=check, status=status, detail=detail))

    if meta["crs"] == "UNDEFINED":
        add("CRS defined", "WARN", f"No CRS in file - assuming {cfg.assumed_crs}")
    else:
        add("CRS defined", "PASS", meta["crs"])
    if meta["nodata"] is None:
        add("NoData value set", "WARN", "No nodata value defined in the file header")
    else:
        add("NoData value set", "PASS", f"nodata = {meta['nodata']}")
    if meta["bands"] != 1:
        add("Single band", "WARN", f"{meta['bands']} bands - only band 1 is used")
    if abs(abs(meta["res_x"]) - abs(meta["res_y"])) > 1e-6 * abs(meta["res_x"]):
        add("Square cells", "WARN", f"res_x={meta['res_x']}, res_y={meta['res_y']}")
    else:
        add("Square cells", "PASS", f"cell size {abs(meta['res_x']):g} map units")
    if st["std"] == 0:
        add("Not constant", "FAIL", "All valid pixels have the same value")
    if st["n_nonfinite"] > 0:
        add("NaN / inf values", "WARN", f"{st['n_nonfinite']:,} non-finite pixels not flagged as nodata")
    else:
        add("NaN / inf values", "PASS", "none outside nodata")
    if st["nodata_pct"] > cfg.max_nodata_pct_warn:
        add("NoData coverage", "WARN", f"{st['nodata_pct']:.1f}% of the grid is nodata")
    else:
        add("NoData coverage", "PASS", f"{st['nodata_pct']:.1f}% nodata (survey edges / outside footprint)")
    if max(abs(st["min"]), abs(st["max"])) > 1e6:
        add("Plausible value range", "FAIL", f"min={st['min']:.4g}, max={st['max']:.4g} - possible unflagged fill value")
    else:
        add("Plausible value range", "PASS", f"min={st['min']:.4g}, max={st['max']:.4g}")
    if spec.get("nonneg"):
        if st["neg_pct"] > 0.1:
            add("Non-negative product", "WARN", f"{st['neg_pct']:.2f}% negative values in an amplitude product")
        elif st["neg_pct"] > 0:
            add("Non-negative product", "INFO", f"{st['n_negative']:,} tiny negative values ({st['neg_pct']:.4f}%)")
        else:
            add("Non-negative product", "PASS", "no negative values")
    if key == "TILT":
        u = st["unit_detected"]
        add("Tilt value range", "PASS" if u in ("radians", "degrees") else "WARN",
            f"values consistent with {u}" if u != "unknown" else f"range {st['min']:.3g} to {st['max']:.3g} fits neither radians nor degrees")
    if st["zero_pct"] > 1.0:
        add("Exact zeros", "WARN", f"{st['zero_pct']:.2f}% of valid pixels are exactly 0 (possible fill value)")
    else:
        add("Exact zeros", "PASS", f"{st['zero_pct']:.3f}% exact zeros")
    if st["spike_pct"] > cfg.spike_pct_warn:
        add("Isolated spikes", "WARN", f"{st['n_spikes']:,} pixels ({st['spike_pct']:.3f}%) deviate from their 5x5 median by more than {cfg.spike_k:g} robust sigma - inspect for noise / bad line data")
    else:
        add("Isolated spikes", "PASS", f"{st['n_spikes']:,} pixels ({st['spike_pct']:.4f}%) flagged by the local spike test")
    add("Distribution tails", "INFO", f"{st['outlier_pct']:.2f}% of pixels beyond {cfg.outlier_mad_k:g} robust sigma of the global median (heavy tails are normal for magnetic anomalies)")
    add("Overviews present", "INFO", meta["overviews"] if meta["overviews"] != "[]" else "none (not required)")
    return rows


def cross_checks(meta_df):
    rows = []

    def add(check, status, detail):
        rows.append(dict(product="ALL", check=check, status=status, detail=detail))

    if len(meta_df) < 2:
        return rows
    ref = meta_df.iloc[0]
    tol = abs(ref.res_x) * 1e-6
    # nodata may be missing (None/NaN) for some rasters - build plain strings so pandas versions behave the same
    nodata_vals = {"not set" if pd.isna(v) else f"{v:g}" for v in meta_df["nodata"]}
    for name, cond, detail in [
        ("Same CRS", meta_df.crs.nunique() == 1, ", ".join(sorted(meta_df.crs.unique()))),
        ("Same cell size", (np.ptp(meta_df.res_x.abs()) <= tol) and (np.ptp(meta_df.res_y.abs()) <= tol),
         ", ".join(sorted({f"{abs(r):g}" for r in meta_df.res_x}))),
        ("Same grid shape", meta_df[["width", "height"]].drop_duplicates().shape[0] == 1,
         "; ".join(sorted({f"{w}x{h}" for w, h in zip(meta_df.width, meta_df.height)}))),
        ("Same extent", all(np.ptp(meta_df[c]) <= max(tol, 1e-9) for c in ("left", "right", "top", "bottom")),
         f"left {meta_df.left.min():.2f}..{meta_df.left.max():.2f}, top {meta_df.top.min():.2f}..{meta_df.top.max():.2f}"),
        ("Same nodata value", len(nodata_vals) == 1, ", ".join(sorted(nodata_vals))),
    ]:
        add(name, "PASS" if cond else "WARN", detail if cond else detail + " (products differ - they will be resampled to a common grid)")
    return rows


def run_inspection_qc(cfg, paths, products):
    metas, stats, checks, samples = [], [], [], {}
    for key, path in paths.items():
        log.info("Inspecting %s (%s)", key, path.name)
        meta = inspect_raster(key, path)
        spec = products[key]
        try:
            st, smp = raster_statistics(key, path, spec, cfg)
        except Exception as exc:
            log.error("  QC failed for %s: %s", key, exc)
            checks.append(dict(product=key, check="Readable with valid data", status="FAIL", detail=str(exc)))
            metas.append(meta)
            continue
        metas.append(meta)
        stats.append(st)
        samples[key] = smp
        checks.extend(rule_checks(key, spec, meta, st, cfg))
        log.info("  %dx%d px, cell %g, valid %.1f%%, range %.4g to %.4g",
                 meta["width"], meta["height"], abs(meta["res_x"]), st["valid_pct"], st["min"], st["max"])
    meta_df, stat_df = pd.DataFrame(metas), pd.DataFrame(stats)
    checks.extend(cross_checks(meta_df))
    chk_df = pd.DataFrame(checks)

    status = (chk_df[chk_df["product"] != "ALL"]
              .assign(lvl=lambda d: d.status.map(STATUS_ORDER))
              .groupby("product")["lvl"].max()
              .map({0: "PASS", 1: "WARN", 2: "FAIL"}).rename("overall").reset_index())
    n_warn = chk_df[chk_df.status == "WARN"].groupby("product").size().rename("warnings")
    status = status.merge(n_warn, on="product", how="left").fillna({"warnings": 0})

    cfg.tables_dir.mkdir(parents=True, exist_ok=True)
    meta_df.to_csv(cfg.tables_dir / "raster_metadata.csv", index=False)
    stat_df.to_csv(cfg.tables_dir / "raster_statistics.csv", index=False)
    chk_df.to_csv(cfg.tables_dir / "qc_checks.csv", index=False)
    status.to_csv(cfg.tables_dir / "qc_status.csv", index=False)
    np.savez_compressed(cfg.qc_dir / "qc_samples.npz", **samples)
    log.info("QC complete: %d PASS, %d WARN, %d FAIL products",
             (status.overall == "PASS").sum(), (status.overall == "WARN").sum(), (status.overall == "FAIL").sum())
    return dict(meta=meta_df, stats=stat_df, checks=chk_df, status=status, samples=samples)
