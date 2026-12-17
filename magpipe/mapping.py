"""Step 6 - final PNG + PDF maps (matplotlib) and a combined PDF map atlas."""
import datetime as dt

import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap, Normalize, PowerNorm
from matplotlib.cm import ScalarMappable
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter

from rasterio.enums import Resampling

from .utils import grid_extent, log, make_grid, read_on_grid, unit_for

plt.rcParams.update({"font.size": 9, "axes.titlesize": 12, "axes.titleweight": "bold"})
GREY = "#d9d9d9"


class Saver:
    def __init__(self, cfg, atlas):
        self.cfg, self.atlas, self.saved = cfg, atlas, []

    def save(self, fig, name):
        png, pdf = self.cfg.png_dir / f"{name}.png", self.cfg.pdf_dir / f"{name}.pdf"
        fig.savefig(png, dpi=self.cfg.map_dpi, bbox_inches="tight", facecolor="white")
        fig.savefig(pdf, bbox_inches="tight", facecolor="white")
        if self.atlas is not None:
            self.atlas.savefig(fig, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        self.saved.append(name)
        log.info("  map saved: %s (.png/.pdf)", name)


# --------------------------------------------------------------------------- cartographic furniture
def style_axes(ax, extent, projected=True):
    l, r, b, t = extent
    ax.set_xlim(l, r)
    ax.set_ylim(b, t)
    ax.set_facecolor(GREY)
    ax.grid(True, color="white", alpha=0.35, lw=0.5)
    ax.tick_params(labelsize=8)
    if projected:
        f = FuncFormatter(lambda v, _: f"{v / 1000:.0f}")
        ax.xaxis.set_major_formatter(f)
        ax.yaxis.set_major_formatter(f)
        ax.set_xlabel("Easting (km)")
        ax.set_ylabel("Northing (km)")
    else:
        ax.set_xlabel("Longitude")
        ax.set_ylabel("Latitude")
    ax.set_aspect("equal")


def scalebar(ax, extent):
    l, r, b, t = extent
    width_km = (r - l) / 1000
    nice = [1, 2, 5, 10, 20, 25, 50, 100]
    length = max([n for n in nice if n <= width_km * 0.25] or [1]) * 1000
    x0, y0 = l + (r - l) * 0.04, b + (t - b) * 0.05
    ax.plot([x0, x0 + length], [y0, y0], color="k", lw=4, solid_capstyle="butt", zorder=10)
    ax.plot([x0, x0 + length / 2], [y0, y0], color="w", lw=2, solid_capstyle="butt", zorder=11)
    ax.text(x0 + length / 2, y0 + (t - b) * 0.012, f"{length / 1000:g} km", ha="center", va="bottom", fontsize=8,
            zorder=12, bbox=dict(fc="white", ec="none", alpha=0.7, pad=1))


def north_arrow(ax):
    ax.annotate("N", xy=(0.95, 0.95), xytext=(0.95, 0.85), xycoords="axes fraction", ha="center", va="center",
                fontsize=12, fontweight="bold", zorder=12,
                arrowprops=dict(facecolor="k", width=3, headwidth=10, headlength=10))


def footer(fig, cfg, grid, extra=""):
    crs = grid["crs"].to_string() if grid["crs"] else "unknown CRS"
    fig.text(0.01, -0.01, f"CRS: {crs}  |  Cell size: {grid['pixel']:.0f} m (map grid)  |  {cfg.credit}  {extra}",
             fontsize=6.5, color="#444444", ha="left", va="top")


def norm_for(spec, arr, cfg):
    v = arr[np.isfinite(arr)]
    if v.size == 0:
        return Normalize(0, 1)
    if spec["symmetric"]:
        m = np.percentile(np.abs(v), cfg.stretch[1]) or 1.0
        return Normalize(-m, m)
    if spec["nonneg"]:
        return PowerNorm(0.5, vmin=0, vmax=np.percentile(v, 99) or 1.0)
    lo, hi = np.percentile(v, cfg.stretch)
    return Normalize(lo, hi)


def cmap_of(name):
    c = plt.get_cmap(name).copy()
    c.set_bad(GREY)
    return c


# --------------------------------------------------------------------------- individual maps
def product_map(key, spec, arr, grid, cfg, saver, shade=None):
    ext = grid_extent(grid)
    norm, cmap = norm_for(spec, arr, cfg), cmap_of(spec["cmap"])
    unit = unit_for(key, spec, arr)
    fig, ax = plt.subplots(figsize=(11, 8))
    if shade is not None:
        rgba = cmap(norm(np.nan_to_num(arr, nan=norm.vmin)))
        rgba[..., :3] *= (0.35 + 0.65 * shade)[..., None]
        rgba[~np.isfinite(arr)] = (0.85, 0.85, 0.85, 1)
        ax.imshow(rgba, extent=ext, origin="upper", interpolation="nearest")
        im = ScalarMappable(norm=norm, cmap=cmap)
        title = f"{spec['title']} - shaded relief"
    else:
        im = ax.imshow(np.ma.masked_invalid(arr), extent=ext, origin="upper", cmap=cmap, norm=norm,
                       interpolation="nearest")
        title = spec["title"]
    cb = fig.colorbar(im, ax=ax, shrink=0.78, pad=0.02, extend="both" if not spec["nonneg"] else "max")
    cb.set_label(unit)
    style_axes(ax, ext, grid["crs"] is not None and grid["crs"].is_projected)
    scalebar(ax, ext)
    north_arrow(ax)
    ax.set_title(f"{title}\n{cfg.study_area}", loc="left")
    footer(fig, cfg, grid)
    saver.save(fig, f"map_{key}" + ("_shaded" if shade is not None else ""))


def overview_panel(stack, specs, grid, cfg, saver, extra=None):
    ext = grid_extent(grid)
    items = [(k, specs[k], a) for k, a in stack.items()]
    if extra is not None:
        items.append(extra)
    n = len(items)
    cols = 4
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(5.2 * cols, 4.6 * rows))
    axes = np.atleast_1d(axes).ravel()
    for ax, (k, spec, a) in zip(axes, items):
        im = ax.imshow(np.ma.masked_invalid(a), extent=ext, origin="upper", cmap=cmap_of(spec["cmap"]),
                       norm=norm_for(spec, a, cfg), interpolation="nearest")
        ax.set_facecolor(GREY)
        ax.set_aspect("equal")
        ax.set_xticks([])
        ax.set_yticks([])
        ax.set_title(spec["title"], fontsize=9)
        cb = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
        cb.set_label(unit_for(k, spec, a), fontsize=8)
        cb.ax.tick_params(labelsize=7)
    for ax in axes[n:]:
        ax.axis("off")
    fig.suptitle(f"Airborne magnetic products - overview ({cfg.study_area})", fontsize=14, fontweight="bold")
    footer(fig, cfg, grid)
    saver.save(fig, "overview_all_products")


def correlation_figure(cfg, saver):
    fp, fs = cfg.tables_dir / "correlation_pearson.csv", cfg.tables_dir / "correlation_spearman.csv"
    if not (fp.exists() and fs.exists()):
        return
    fig, axes = plt.subplots(1, 2, figsize=(14, 6.4))
    for ax, f, name in zip(axes, (fp, fs), ("Pearson", "Spearman (rank)")):
        df = pd.read_csv(f, index_col=0)
        im = ax.imshow(df.values, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(df)), df.columns, rotation=45, ha="right")
        ax.set_yticks(range(len(df)), df.index)
        for i in range(len(df)):
            for j in range(len(df)):
                v = df.values[i, j]
                ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                        color="white" if abs(v) > 0.6 else "black")
        ax.set_title(f"{name} correlation between products")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
    fig.suptitle("Magnetic product comparison (common valid pixels)", fontsize=14, fontweight="bold")
    fig.text(0.01, 0.0, cfg.credit, fontsize=6.5, color="#444444")
    saver.save(fig, "product_correlation")


def histogram_figure(stack, specs, cfg, saver):
    n = len(stack)
    cols = 4
    rows = int(np.ceil(n / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(4.6 * cols, 3.4 * rows))
    axes = np.atleast_1d(axes).ravel()
    rng = np.random.default_rng(0)
    for ax, (k, a) in zip(axes, stack.items()):
        v = a[np.isfinite(a)]
        if v.size > 400_000:
            v = rng.choice(v, 400_000, replace=False)
        lo, hi = np.percentile(v, [0.5, 99.5])
        ax.hist(v, bins=100, range=(lo, hi), color="#3b6fb6", alpha=0.85)
        ax.axvline(np.median(v), color="crimson", lw=1.2, label=f"median {np.median(v):.3g}")
        ax.set_title(f"{k}  ({unit_for(k, specs[k], a)})", fontsize=10)
        ax.set_yscale("log")
        ax.legend(fontsize=7, loc="upper right")
        ax.tick_params(labelsize=7)
    for ax in axes[n:]:
        ax.axis("off")
    fig.suptitle("Value distributions of the clipped products (0.5-99.5 percentile, log counts)",
                 fontsize=13, fontweight="bold")
    fig.tight_layout()
    saver.save(fig, "qc_histograms")


def anomaly_maps(score, cls, edges, shade, polys, thresholds, base_arr, base_spec, grid, cfg, saver):
    ext = grid_extent(grid)
    proj = grid["crs"] is not None and grid["crs"].is_projected

    # 1. continuous score
    fig, ax = plt.subplots(figsize=(11, 8))
    im = ax.imshow(np.ma.masked_invalid(score), extent=ext, origin="upper", cmap=cmap_of("inferno"), vmin=0, vmax=1,
                   interpolation="nearest")
    fig.colorbar(im, ax=ax, shrink=0.78, pad=0.02).set_label("composite percentile score (0-1)")
    style_axes(ax, ext, proj); scalebar(ax, ext); north_arrow(ax)
    ax.set_title(f"Composite magnetic anomaly score\n{cfg.study_area}", loc="left")
    footer(fig, cfg, grid, "Score = mean percentile rank of AS, RTP HGM, HGPSG and |RTP 1VD|.")
    saver.save(fig, "map_anomaly_score")

    # 2. classes
    colors = ["#2c7bb6", "#abd9e9", "#fdae61", "#d7191c"]
    labels = ["Low", "Moderate", "High", "Very high"]
    fig, ax = plt.subplots(figsize=(11, 8))
    ax.imshow(np.ma.masked_equal(cls, 0), extent=ext, origin="upper", cmap=ListedColormap(colors), vmin=0.5, vmax=4.5,
              interpolation="nearest")
    ax.legend(handles=[Patch(fc=c, label=f"{lb}") for c, lb in zip(colors, labels)], title="Anomaly class",
              loc="upper left", fontsize=8, framealpha=0.9)
    style_axes(ax, ext, proj); scalebar(ax, ext); north_arrow(ax)
    t1, t2, t3 = thresholds
    ax.set_title(f"Magnetic anomaly classes\n{cfg.study_area}", loc="left")
    footer(fig, cfg, grid, f"Class breaks at score {t1:.2f} / {t2:.2f} / {t3:.2f} (percentiles {cfg.class_percentiles}).")
    saver.save(fig, "map_anomaly_classes")

    # 3. interpretation map
    fig, ax = plt.subplots(figsize=(11, 8))
    norm, cmap = norm_for(base_spec, base_arr, cfg), plt.get_cmap("Greys_r")
    g = cmap(norm(np.nan_to_num(base_arr, nan=norm.vmin)))
    g[..., :3] *= (0.45 + 0.55 * shade)[..., None]
    g[~np.isfinite(base_arr)] = (0.85, 0.85, 0.85, 1)
    ax.imshow(g, extent=ext, origin="upper", interpolation="nearest")
    handles = []
    if edges is not None:
        rgba = np.zeros(edges.shape + (4,), dtype="float32")
        rgba[edges == 1] = (0.0, 0.8, 1.0, 0.9)
        ax.imshow(rgba, extent=ext, origin="upper", interpolation="nearest")
        handles.append(Line2D([0], [0], color=(0.0, 0.8, 1.0), lw=3, label="Tilt zero-crossing (source edge)"))
    if polys is not None and len(polys):
        polys.boundary.plot(ax=ax, color="#ff2a2a", linewidth=0.8)
        handles.append(Line2D([0], [0], color="#ff2a2a", lw=1.5, label="Very-high anomaly polygon"))
        for _, r in polys.head(cfg.top_n_labels).iterrows():
            c = r.geometry.representative_point()
            ax.text(c.x, c.y, r["anomaly_id"], fontsize=7, color="white", fontweight="bold", ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.15", fc="#b00000", ec="none", alpha=0.85), zorder=9)
    if handles:
        ax.legend(handles=handles, loc="upper left", fontsize=8, framealpha=0.9)
    style_axes(ax, ext, proj); scalebar(ax, ext); north_arrow(ax)
    ax.set_title(f"Magnetic anomaly interpretation (top {cfg.top_n_labels} anomalies labelled)\n{cfg.study_area}",
                 loc="left")
    footer(fig, cfg, grid, "Background: TMI shaded relief. Interpretation is indicative - validate against geology.")
    saver.save(fig, "map_anomaly_interpretation")


def title_page(cfg, grid, keys, aoi_text, saver_atlas):
    fig = plt.figure(figsize=(11.7, 8.3))
    fig.text(0.07, 0.80, "Airborne Magnetic Data Processing,\nGeological Anomaly Mapping and QC", fontsize=26,
             fontweight="bold", va="top")
    fig.text(0.07, 0.60, f"{cfg.study_area}", fontsize=15, va="top")
    fig.text(0.07, 0.52, f"Map atlas generated {dt.date.today():%d %B %Y}", fontsize=11, va="top")
    crs = grid["crs"].to_string() if grid["crs"] else "unknown"
    fig.text(0.07, 0.44, f"Products: {', '.join(keys)}\nMap CRS: {crs}\nArea of interest: {aoi_text}",
             fontsize=11, va="top", linespacing=1.6)
    fig.text(0.07, 0.10, cfg.credit, fontsize=8, color="#444444")
    saver_atlas.savefig(fig)
    plt.close(fig)


# --------------------------------------------------------------------------- driver
def run_maps(cfg, processed, products):
    cfg.png_dir.mkdir(parents=True, exist_ok=True)
    cfg.pdf_dir.mkdir(parents=True, exist_ok=True)
    first = next(iter(processed.values()))
    grid = make_grid(first, cfg.max_map_pixels)
    stack = {k: read_on_grid(p, grid) for k, p in processed.items()}

    def load(name, nearest=False):
        p = cfg.geotiff_dir / name
        if not p.exists():
            return None
        return read_on_grid(p, grid, Resampling.nearest if nearest else None)

    score = load("anomaly_score.tif")
    cls = load("anomaly_class.tif", nearest=True)
    if cls is not None:
        cls = np.nan_to_num(cls, nan=0).astype(int)
    base = "TMI_IGRF" if "TMI_IGRF" in stack else next(iter(stack))
    hs = load(f"{base.lower()}_hillshade.tif")
    edges = load("tilt_zero_crossings.tif", nearest=True)
    if edges is not None:
        edges = (np.nan_to_num(edges, nan=0) == 1).astype(int)
    polys = None
    pg = cfg.vector_dir / "anomaly_polygons.gpkg"
    if pg.exists():
        polys = gpd.read_file(pg, layer="anomalies")
    thresholds = (np.nan,) * 3
    if score is not None:
        sv = score[np.isfinite(score)]
        thresholds = tuple(np.percentile(sv, cfg.class_percentiles))

    aoi_text = "full survey extent"
    ap = cfg.vector_dir / "aoi.gpkg"
    if ap.exists():
        b = gpd.read_file(ap).total_bounds
        aoi_text = f"E {b[0]/1000:.0f}-{b[2]/1000:.0f} km, N {b[1]/1000:.0f}-{b[3]/1000:.0f} km"

    with PdfPages(cfg.pdf_dir / "Magnetic_Map_Atlas.pdf") as atlas:
        title_page(cfg, grid, list(stack), aoi_text, atlas)
        saver = Saver(cfg, atlas)
        extra = None
        if score is not None:
            extra = ("SCORE", dict(title="Composite anomaly score", cmap="inferno", nonneg=False, symmetric=False,
                                   unit="0-1"), score)
        overview_panel(stack, products, grid, cfg, saver, extra)
        for k, a in stack.items():
            product_map(k, products[k], a, grid, cfg, saver)
        if hs is not None and base in stack:
            product_map(base, products[base], stack[base], grid, cfg, saver, shade=hs)
        if score is not None and cls is not None:
            anomaly_maps(score, cls, edges,
                         hs if hs is not None else np.ones_like(score), polys, thresholds, stack[base],
                         products[base], grid, cfg, saver)
        correlation_figure(cfg, saver)
        histogram_figure(stack, products, cfg, saver)
    log.info("Atlas written: %s", cfg.pdf_dir / "Magnetic_Map_Atlas.pdf")
    return saver.saved
