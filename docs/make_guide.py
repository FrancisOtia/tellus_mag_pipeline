from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, Paragraph, Preformatted, SimpleDocTemplate, Spacer, Table, TableStyle)

ss = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=ss["Title"], fontSize=19, leading=23, textColor=colors.HexColor("#1f3b63"), spaceAfter=2)
H2 = ParagraphStyle("H2", parent=ss["Heading2"], fontSize=12, textColor=colors.HexColor("#1f3b63"), spaceBefore=9, spaceAfter=3)
B = ParagraphStyle("B", parent=ss["BodyText"], fontSize=9.2, leading=12.4)
SM = ParagraphStyle("SM", parent=B, fontSize=8.4, leading=10.8)
CODE = ParagraphStyle("CODE", fontName="Courier", fontSize=8.4, leading=10.6, backColor=colors.HexColor("#f0f3f8"),
                      borderPadding=4, leftIndent=4, spaceBefore=2, spaceAfter=4)

def code(t): return Preformatted(t.strip("\n"), CODE)
def tbl(rows, widths, hdr=True):
    t = Table([[Paragraph(str(c), SM) for c in r] for r in rows], colWidths=widths, repeatRows=1 if hdr else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.25, colors.grey), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if hdr: st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe7f3")))
    t.setStyle(TableStyle(st)); return t

doc = SimpleDocTemplate("docs/How_To_Run_Magnetic_Pipeline.pdf", pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                        topMargin=14 * mm, bottomMargin=13 * mm, title="How to run the airborne magnetic pipeline")
S = [Paragraph("Airborne Magnetic Pipeline - How to Run It", H1),
     Paragraph("BGS Tellus South West | QC, clipping, reprojection, GeoTIFF analysis, PNG/PDF maps | no download step", SM),
     Spacer(1, 4),
     Paragraph("1. What you need", H2),
     Paragraph("The seven Tellus GeoTIFFs already saved in <font face='Courier'>C:\\gisprojects\\TellusSW_magnetics</font> "
               "(M_TMI_AS, HGPSG, IGRF, PSG, RTP_1VD, RTP_HGM, TILT - each <font face='Courier'>_DATA.tif</font>), and "
               "the free <b>uv</b> package manager. uv installs Python and every library for you; no conda and no GDAL install are needed.", B),
     Paragraph("2. One-time setup", H2),
     Paragraph("Install uv: in Windows PowerShell run the first line below (macOS/Linux: <font face='Courier'>curl -LsSf https://astral.sh/uv/install.sh | sh</font>). Then, inside the project folder, run <font face='Courier'>uv sync</font>.", B),
     code("""
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
uv sync
"""),
     Paragraph("Unzip <font face='Courier'>tellus_mag_pipeline.zip</font> anywhere (for example "
               "<font face='Courier'>C:\\gisprojects\\</font>) and open a terminal (PowerShell) in that folder. <font face='Courier'>uv sync --frozen</font> reproduces the exact locked versions.", B),
     Paragraph("3. Test the install first (optional, about 1 minute)", H2),
     code("""
uv run python tools/make_demo_data.py
uv run python run_pipeline.py --input demo_data\\TellusSW_magnetics --project-dir demo_run
"""),
     Paragraph("This builds seven synthetic rasters and runs the whole pipeline into <font face='Courier'>demo_run\\outputs</font>.", B),
     Paragraph("4. Run on your real data", H2),
     code("""
uv run python run_pipeline.py
"""),
     Paragraph("That is the only command needed. It runs all six steps in order and logs progress to the screen and to "
               "<font face='Courier'>outputs\\logs\\pipeline.log</font>. Large rasters take longer (minutes); the maps step is the slowest.", B),
     Spacer(1, 3),
     tbl([["Step", "What it does", "Main output"],
          ["1 stage", "Copies your folder into data\\raw (originals are never changed)", "data\\raw, tables\\data_manifest.csv"],
          ["2 qc", "Reads CRS, cell size, extent, nodata; exact statistics; spike, range, nodata and cross-raster checks", "tables\\raster_*.csv, qc_checks.csv"],
          ["3 process", "Builds the AOI with GeoPandas, clips every raster, reprojects to EPSG:27700 if needed", "data\\processed\\clipped\\*_clip.tif"],
          ["4 analyze", "Correlations, composite anomaly score and classes, tilt zero-crossings, texture, hillshade, anomaly polygons", "outputs\\geotiff, outputs\\vector"],
          ["5 maps", "PNG + PDF map for every product and analysis, overview panel, histograms, combined atlas", "outputs\\maps\\png and \\pdf"],
          ["6 report", "Raster quality-control report", "outputs\\qc\\QC_report.pdf"]],
         [20 * mm, 100 * mm, 58 * mm]),
     Paragraph("5. Common options", H2),
     tbl([["Command", "Effect"],
          ["uv run python run_pipeline.py --input \"D:\\data\\Tellus\"", "Use a different input folder"],
          ["uv run python run_pipeline.py --full-extent", "Skip clipping and process the whole survey"],
          ["uv run python run_pipeline.py --bbox -5.4 50.1 -4.8 50.4", "Clip to a WGS84 box (min lon, min lat, max lon, max lat)"],
          ["uv run python run_pipeline.py --aoi area.gpkg", "Clip to your own polygon (shp, gpkg, geojson)"],
          ["uv run python run_pipeline.py --steps maps report", "Re-run only chosen steps (steps: stage qc process analyze maps report)"],
          ["uv run python run_pipeline.py --no-stage", "Read straight from the input folder; do not copy to data\\raw"]],
         [78 * mm, 100 * mm]),
     Paragraph("6. Where to look afterwards", H2),
     Paragraph("<b>outputs\\maps\\pdf\\Magnetic_Map_Atlas.pdf</b> - every map in one file. "
               "<b>outputs\\qc\\QC_report.pdf</b> - status per raster with PASS / WARN / FAIL checks. "
               "<b>outputs\\geotiff</b> - open directly in QGIS. <b>outputs\\vector\\anomaly_polygons.gpkg</b> - ranked anomalies "
               "with area, mean score and maximum signal. <b>outputs\\tables\\anomaly_table.csv</b> - the same table with "
               "lon/lat centroids.", B),
     KeepTogether([Paragraph("7. Settings you may want to change (config.py)", H2),
     tbl([["Setting", "Default", "Meaning"],
          ["input_dir", "C:\\gisprojects\\TellusSW_magnetics", "Folder with the downloaded GeoTIFFs"],
          ["aoi_bbox_wgs84", "(-5.55, 50.05, -4.65, 50.45)", "Default clip box (Camborne - Redruth - St Austell); None = whole survey"],
          ["target_crs / assumed_crs", "EPSG:27700", "Output CRS / CRS assumed if a file has none"],
          ["class_percentiles", "(50, 80, 95)", "Break points of the anomaly classes"],
          ["min_anomaly_area_m2", "250 000", "Smallest anomaly polygon kept (0.25 km2)"],
          ["spike_k, spike_pct_warn", "12, 0.0001", "Spike-test strength and warning level for QC"],
          ["max_map_pixels", "4 000 000", "Maps are drawn at this resolution at most (GeoTIFFs stay full resolution)"]],
         [42 * mm, 52 * mm, 84 * mm])]),
     Paragraph("8. If something goes wrong", H2),
     tbl([["Message", "Fix"],
          ["Input folder not found", "Pass --input with the correct folder or edit input_dir in config.py"],
          ["Expected file not found ...", "A product name differs; check spelling against the PRODUCTS table in config.py (matching ignores case)"],
          ["AOI does not overlap the raster", "The box is outside the survey; use --full-extent or a different --bbox"],
          ["ModuleNotFoundError", "Always start commands with uv run, and run uv sync again"],
          ["Out of memory on the full survey", "Lower max_analysis_pixels and max_map_pixels in config.py"],
          ["Anything else", "Open outputs\\logs\\traceback.txt"]],
         [58 * mm, 120 * mm]),
     Spacer(1, 4),
     Paragraph("Respect the BGS licence document supplied with the Tellus data when you publish maps. Anomaly results are a "
               "screening aid and should be checked against geology and flight-line data.", SM)]
doc.build(S)
