# Airborne Magnetic Data Processing, Anomaly Mapping and QC (BGS Tellus South West)

One command turns the seven downloaded Tellus magnetic GeoTIFFs into QC tables, a QC report, clipped /
reprojected rasters, derived GeoTIFFs, anomaly polygons and final PNG + PDF maps.
There is **no download step** - the pipeline reads the folder you already have
(default `C:\gisprojects\TellusSW_magnetics`).

## Quick start (uv - no conda needed)
1. Install uv (once)
   * Windows PowerShell: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   * macOS / Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`
2. Open a terminal in the project folder and create the environment:
```bat
uv sync
```
3. Run the whole pipeline:
```bat
uv run python run_pipeline.py
```
`uv sync` reads `pyproject.toml` and `uv.lock`, creates `.venv` and downloads Python if needed. rasterio, geopandas and
shapely ship binary wheels, so no separate GDAL install is required. Use `uv sync --frozen` to reproduce the exact locked versions.

Other useful runs:
```bat
uv run python run_pipeline.py --input "D:\data\TellusSW_magnetics"
uv run python run_pipeline.py --full-extent                      # no clipping
uv run python run_pipeline.py --bbox -5.4 50.1 -4.8 50.4         # custom WGS84 box
uv run python run_pipeline.py --aoi my_area.gpkg                 # clip with your own polygon
uv run python run_pipeline.py --steps maps report                # re-run selected steps only
uv run python tools/make_demo_data.py                            # synthetic data to test the install
```

## Pipeline steps
| # | Step | What happens |
|---|------|--------------|
| 1 | stage | Copies the input folder to `data/raw/` (originals untouched) and writes a manifest |
| 2 | qc | Metadata (CRS, cell size, extent, nodata) + exact statistics + rule-based checks per raster and across rasters |
| 3 | process | GeoPandas AOI -> clip each raster -> reproject to EPSG:27700 if needed -> `data/processed/clipped/` |
| 4 | analyze | Correlation of products, composite anomaly score and classes, tilt zero-crossings, local texture, hillshade, anomaly polygons |
| 5 | maps | One PNG + PDF per product and analysis map, overview panel, correlation, histograms, combined PDF atlas |
| 6 | report | `outputs/qc/QC_report.pdf` and `.md` |

## Outputs
```
data/raw/                      copy of the downloaded data
data/processed/clipped/        <PRODUCT>_clip.tif   (clipped, target CRS, nodata -9999)
outputs/geotiff/               anomaly_score, anomaly_class, tilt_zero_crossings, tmi_igrf_local_std, tmi_igrf_hillshade
outputs/vector/                aoi.gpkg, anomaly_polygons.gpkg
outputs/tables/                metadata, statistics, qc_checks, correlations, anomaly_table, processing_log (CSV)
outputs/qc/                    QC_report.pdf, QC_report.md
outputs/maps/png|pdf/          all maps;  pdf/Magnetic_Map_Atlas.pdf = every map in one file
outputs/logs/                  pipeline.log, run_summary.json
```

## Settings (config.py)
Study-area bounding box / AOI file, target CRS, cell size, anomaly components and class percentiles,
minimum anomaly area, QC thresholds, map stretch and DPI.  The default AOI is the Camborne - Redruth -
St Austell district; use `--full-extent` for the whole survey.

## Method notes and limitations
* QC statistics are exact at full resolution (block-wise); percentiles come from a decimated sample.
* The spike test compares each pixel with the median of its 5 x 5 neighbourhood; flagged pixels are reported, never altered.
* Anomaly score = mean percentile rank of Analytic Signal, RTP horizontal gradient, HGPSG and |RTP 1VD|.
  It is a screening tool, not a geological interpretation.
* Tilt zero-crossings approximate source edges only where the signal is strong and the data are low-noise.
* Analysis and maps are decimated automatically above `max_analysis_pixels` / `max_map_pixels`; the clipped GeoTIFFs stay full resolution.
* Respect the BGS licence supplied with the Tellus data when publishing maps.
