#!/usr/bin/env python
"""
Airborne magnetic pipeline - one command runs everything:

    python run_pipeline.py                      # uses the folder set in config.py
    python run_pipeline.py --input "C:\\gisprojects\\TellusSW_magnetics"
    python run_pipeline.py --full-extent        # no clipping, whole survey
    python run_pipeline.py --bbox -5.4 50.1 -4.8 50.4
    python run_pipeline.py --steps maps report  # re-run only some steps
"""
import argparse
import json
import sys
import time
import traceback
from pathlib import Path

import config
from magpipe.analysis import run_analysis
from magpipe.inspect_qc import run_inspection_qc
from magpipe.mapping import run_maps
from magpipe.process import process_all
from magpipe.report import run_report
from magpipe.stage import find_products, resolve_source_dir, stage_raw
from magpipe.utils import log, setup_logging, timed

STEPS = ["stage", "qc", "process", "analyze", "maps", "report"]


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", type=Path, help="folder holding the downloaded Tellus GeoTIFFs")
    p.add_argument("--project-dir", type=Path, help="where data/ and outputs/ are written (default: this folder)")
    p.add_argument("--aoi", type=Path, help="vector file (shp/gpkg/geojson) used to clip the rasters")
    p.add_argument("--bbox", type=float, nargs=4, metavar=("MINLON", "MINLAT", "MAXLON", "MAXLAT"),
                   help="WGS84 bounding box used to clip the rasters")
    p.add_argument("--full-extent", action="store_true", help="skip clipping - process the whole survey")
    p.add_argument("--target-crs", help="output CRS (default EPSG:27700)")
    p.add_argument("--no-stage", action="store_true", help="read straight from the input folder (no copy to data/raw)")
    p.add_argument("--steps", nargs="+", choices=STEPS, default=STEPS, help="run only these steps")
    return p.parse_args()


def build_config(a):
    cfg = config.Config()
    if a.input: cfg.input_dir = a.input
    if a.project_dir: cfg.project_dir = a.project_dir
    if a.aoi: cfg.aoi_file = a.aoi
    if a.bbox: cfg.aoi_bbox_wgs84 = tuple(a.bbox)
    if a.full_extent: cfg.clip_to_aoi = False
    if a.target_crs: cfg.target_crs = a.target_crs
    if a.no_stage: cfg.stage_raw = False
    return cfg


def processed_files(cfg):
    out = {}
    for k in config.PRODUCTS:
        p = cfg.clipped_dir / f"{k}_clip.tif"
        if p.exists():
            out[k] = p
    return out


def main():
    a = parse_args()
    cfg = build_config(a)
    cfg.ensure_dirs()
    setup_logging(cfg.log_dir)
    t0 = time.time()
    steps = [s for s in STEPS if s in a.steps]
    log.info("Pipeline start | input=%s | steps=%s", cfg.input_dir, steps)
    summary = dict(steps={}, errors=[])
    qc = None
    try:
        raw_paths = {}
        if any(s in steps for s in ("stage", "qc", "process")):
            if "stage" in steps and cfg.stage_raw:
                with timed("1/6 Stage raw data"):
                    stage_raw(cfg)
            src_dir = resolve_source_dir(cfg, config.PRODUCTS)
            raw_paths, missing = find_products(src_dir, config.PRODUCTS)
            for m in missing:
                log.warning("Expected file not found in %s: %s", src_dir, m)
            if not raw_paths:
                raise FileNotFoundError(f"No Tellus magnetic GeoTIFFs found in {src_dir}")
            log.info("Found %d of %d products in %s", len(raw_paths), len(config.PRODUCTS), src_dir)

        if "qc" in steps:
            with timed("2/6 Inspection and raster QC"):
                qc = run_inspection_qc(cfg, raw_paths, config.PRODUCTS)
        if "process" in steps:
            with timed("3/6 Clip and reproject"):
                process_all(cfg, raw_paths)
        processed = processed_files(cfg)
        if any(s in steps for s in ("analyze", "maps")) and not processed:
            raise FileNotFoundError("No clipped rasters found - run the 'process' step first")
        if "analyze" in steps:
            with timed("4/6 Analysis and GeoTIFF products"):
                run_analysis(cfg, processed)
        if "maps" in steps:
            with timed("5/6 Maps (PNG + PDF)"):
                summary["maps"] = run_maps(cfg, processed, config.PRODUCTS)
        if "report" in steps:
            with timed("6/6 QC report"):
                if qc is None:
                    import pandas as pd
                    t = cfg.tables_dir
                    qc = dict(meta=pd.read_csv(t / "raster_metadata.csv"), stats=pd.read_csv(t / "raster_statistics.csv"),
                              checks=pd.read_csv(t / "qc_checks.csv"), status=pd.read_csv(t / "qc_status.csv"))
                run_report(cfg, qc)
    except Exception as exc:
        log.error("Pipeline stopped: %s", exc)
        log.debug(traceback.format_exc())
        summary["errors"].append(str(exc))
        (cfg.log_dir / "traceback.txt").write_text(traceback.format_exc(), encoding="utf-8")
        log.info("Full traceback saved to %s", cfg.log_dir / "traceback.txt")
        sys.exit(1)
    summary["seconds"] = round(time.time() - t0, 1)
    (cfg.log_dir / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    log.info("Pipeline finished in %.1f s. Results are in %s", time.time() - t0, cfg.out_dir)


if __name__ == "__main__":
    main()
