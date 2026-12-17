"""
Project configuration.  Edit the values below, or override the common ones
from the command line (run:  python run_pipeline.py --help).
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Tuple, Dict

ROOT = Path(__file__).resolve().parent

# ---------------------------------------------------------------------------
# The seven BGS Tellus South West magnetic products.
#   file       : expected file name inside the input folder
#   nonneg     : product should never be negative (amplitude products)
#   symmetric  : product is centred on zero (derivatives, tilt)
# ---------------------------------------------------------------------------
PRODUCTS: Dict[str, dict] = {
    "TMI_IGRF": dict(file="M_TMI_IGRF_DATA.tif", title="Total Magnetic Intensity (IGRF-corrected)",
                     unit="nT", cmap="Spectral_r", nonneg=False, symmetric=False),
    "RTP_1VD":  dict(file="M_TMI_RTP_1VD_DATA.tif", title="First Vertical Derivative of RTP",
                     unit="nT/m", cmap="RdBu_r", nonneg=False, symmetric=True),
    "AS":       dict(file="M_TMI_AS_DATA.tif", title="Analytic Signal",
                     unit="nT/m", cmap="magma", nonneg=True, symmetric=False),
    "RTP_HGM":  dict(file="M_TMI_RTP_HGM_DATA.tif", title="Horizontal Gradient Magnitude of RTP",
                     unit="nT/m", cmap="magma", nonneg=True, symmetric=False),
    "PSG":      dict(file="M_TMI_PSG_DATA.tif", title="Pseudogravity",
                     unit="arbitrary", cmap="viridis", nonneg=False, symmetric=False),
    "HGPSG":    dict(file="M_TMI_HGPSG_DATA.tif", title="Horizontal Gradient of Pseudogravity",
                     unit="arbitrary", cmap="magma", nonneg=True, symmetric=False),
    "TILT":     dict(file="M_TMI_TILT_DATA.tif", title="Tilt Derivative",
                     unit="auto", cmap="RdBu_r", nonneg=False, symmetric=True),
}


@dataclass
class Config:
    # ---- inputs -----------------------------------------------------------
    input_dir: Path = Path(r"C:\gisprojects\TellusSW_magnetics")
    project_dir: Path = ROOT
    stage_raw: bool = True              # copy the input folder into data/raw (skips files already copied)

    # ---- CRS and clipping ---------------------------------------------------
    assumed_crs: str = "EPSG:27700"     # used only if a raster has no CRS defined
    target_crs: str = "EPSG:27700"      # British National Grid
    target_resolution: Optional[float] = None   # metres; None keeps the native cell size
    force_resample: bool = False
    clip_to_aoi: bool = True
    aoi_file: Optional[Path] = None     # any vector file readable by GeoPandas (overrides the bbox)
    # (min lon, min lat, max lon, max lat) in WGS84. Default: Camborne - Redruth - St Austell
    # mining district. Use --full-extent to process the whole survey instead.
    aoi_bbox_wgs84: Optional[Tuple[float, float, float, float]] = (-5.55, 50.05, -4.65, 50.45)
    resampling: str = "bilinear"        # only used when reprojection is needed

    # ---- quality control ------------------------------------------------------
    qc_sample_pixels: int = 4_000_000
    outlier_mad_k: float = 10.0         # report heavy-tail share beyond median +/- k * 1.4826 * MAD
    max_nodata_pct_warn: float = 60.0
    spike_k: float = 12.0               # local spike test: residual to 5x5 median > k robust sigma
    spike_pct_warn: float = 0.0001      # warn if more than this % of pixels are spikes (tiny: any real spike cluster is worth a look)

    # ---- analysis -----------------------------------------------------------
    max_analysis_pixels: int = 20_000_000
    anomaly_components: Dict[str, str] = field(default_factory=lambda: {
        "AS": "raw", "RTP_HGM": "raw", "HGPSG": "raw", "RTP_1VD": "abs"})
    edge_buffer_px: int = 4             # ignore this many pixels inside the data edge (nodata boundary artefacts)
    class_percentiles: Tuple[float, float, float] = (50.0, 80.0, 95.0)
    min_anomaly_area_m2: float = 250_000.0
    texture_window_m: float = 500.0
    edge_min_score: float = 0.8         # tilt edges are kept only where the anomaly score is above this
    edge_smooth_px: float = 2.0         # Gaussian smoothing (pixels) applied to tilt before finding zero-crossings
    top_n_labels: int = 15

    # ---- mapping ------------------------------------------------------------
    max_map_pixels: int = 4_000_000
    stretch: Tuple[float, float] = (2.0, 98.0)
    map_dpi: int = 200
    study_area: str = "Cornwall and Devon, Southwest England (BGS Tellus South West)"
    credit: str = "Contains British Geological Survey materials (c) UKRI. Data: BGS Tellus South West airborne magnetic survey."

    # ---- output folders (derived) -------------------------------------------
    @property
    def raw_dir(self): return self.project_dir / "data" / "raw"
    @property
    def clipped_dir(self): return self.project_dir / "data" / "processed" / "clipped"
    @property
    def out_dir(self): return self.project_dir / "outputs"
    @property
    def geotiff_dir(self): return self.out_dir / "geotiff"
    @property
    def png_dir(self): return self.out_dir / "maps" / "png"
    @property
    def pdf_dir(self): return self.out_dir / "maps" / "pdf"
    @property
    def vector_dir(self): return self.out_dir / "vector"
    @property
    def tables_dir(self): return self.out_dir / "tables"
    @property
    def qc_dir(self): return self.out_dir / "qc"
    @property
    def log_dir(self): return self.out_dir / "logs"

    def ensure_dirs(self):
        for d in (self.raw_dir, self.clipped_dir, self.geotiff_dir, self.png_dir, self.pdf_dir,
                  self.vector_dir, self.tables_dir, self.qc_dir, self.log_dir):
            d.mkdir(parents=True, exist_ok=True)
