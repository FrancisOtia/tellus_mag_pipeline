"""Step 7 - raster quality-control report (PDF + Markdown) and run summary."""
import datetime as dt
import json

import pandas as pd

from .utils import log

COL = {"PASS": "#d4edda", "INFO": "#e8eef7", "WARN": "#fff3cd", "FAIL": "#f8d7da"}


def _fmt(v, nd=4):
    if isinstance(v, float):
        return f"{v:.{nd}g}"
    return str(v)


def write_markdown(cfg, meta, stats, checks, status):
    L = [f"# Raster quality-control report", f"*Generated {dt.datetime.now():%Y-%m-%d %H:%M}*  ",
         f"Study area: {cfg.study_area}", "", "## Overall status", "", status.to_markdown(index=False), "",
         "## Statistics (full resolution, source rasters)", "",
         stats[["product", "valid_pct", "min", "max", "mean", "std", "spike_pct"]].round(4).to_markdown(index=False),
         "", "## Checks needing attention", ""]
    bad = checks[checks.status.isin(["WARN", "FAIL"])]
    L.append(bad.to_markdown(index=False) if len(bad) else "No warnings or failures.")
    L += ["", "## All checks", "", checks.to_markdown(index=False)]
    (cfg.qc_dir / "QC_report.md").write_text("\n".join(L), encoding="utf-8")


def write_pdf(cfg, meta, stats, checks, status):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    ss = getSampleStyleSheet()
    small = ss["BodyText"].clone("small", fontSize=7.5, leading=9)
    doc = SimpleDocTemplate(str(cfg.qc_dir / "QC_report.pdf"), pagesize=landscape(A4),
                            leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title="Raster quality-control report")
    S = []

    def table(rows, widths=None, status_col=None, font=7.5):
        t = Table(rows, colWidths=widths, repeatRows=1)
        st = [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3b63")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
              ("FONTSIZE", (0, 0), (-1, -1), font), ("GRID", (0, 0), (-1, -1), 0.25, colors.grey),
              ("VALIGN", (0, 0), (-1, -1), "TOP")]
        if status_col is not None:
            for i, r in enumerate(rows[1:], 1):
                txt = r[status_col].text if hasattr(r[status_col], "text") else str(r[status_col])
                st.append(("BACKGROUND", (status_col, i), (status_col, i), colors.HexColor(COL.get(txt, "#ffffff"))))
        t.setStyle(TableStyle(st))
        return t

    S += [Paragraph("Raster Quality-Control Report", ss["Title"]),
          Paragraph(f"{cfg.study_area}<br/>Generated {dt.datetime.now():%d %B %Y, %H:%M}", ss["BodyText"]), Spacer(1, 6)]

    S.append(Paragraph("1. Overall status per product", ss["Heading2"]))
    rows = [["Product", "Status", "Warnings", "Valid %", "Min", "Max", "Mean", "Std", "Spikes %"]]
    st = stats.set_index("product")
    for _, r in status.iterrows():
        s = st.loc[r["product"]] if r["product"] in st.index else None
        rows.append([r["product"], r["overall"], int(r["warnings"])] +
                    ([_fmt(s.valid_pct, 4), _fmt(s["min"]), _fmt(s["max"]), _fmt(s["mean"]), _fmt(s["std"]),
                      _fmt(s.spike_pct, 3)] if s is not None else ["-"] * 6))
    S.append(table(rows, status_col=1))

    S += [Spacer(1, 8), Paragraph("2. Raster inventory", ss["Heading2"])]
    rows = [["Product", "File", "Size (MB)", "Pixels (w x h)", "Cell size", "CRS", "NoData", "dtype"]]
    for _, m in meta.iterrows():
        rows.append([m["product"], Paragraph(m["file"], small), m["size_mb"], f"{m['width']} x {m['height']}",
                     f"{abs(m['res_x']):g}", Paragraph(str(m["crs"]), small), str(m["nodata"]), m["dtype"]])
    S.append(table(rows))

    S += [PageBreak(), Paragraph("3. Cross-product consistency", ss["Heading2"])]
    cc = checks[checks["product"] == "ALL"]
    rows = [["Check", "Status", "Detail"]] + [[r.check, r.status, Paragraph(str(r.detail), small)] for r in cc.itertuples()]
    S.append(table(rows, widths=[45 * mm, 20 * mm, 190 * mm], status_col=1))

    S += [Spacer(1, 8), Paragraph("4. Warnings and failures", ss["Heading2"])]
    bad = checks[checks.status.isin(["WARN", "FAIL"]) & (checks["product"] != "ALL")]
    if len(bad):
        rows = [["Product", "Check", "Status", "Detail"]] + [
            [r.product, r.check, r.status, Paragraph(str(r.detail), small)] for r in bad.itertuples()]
        S.append(table(rows, widths=[28 * mm, 45 * mm, 20 * mm, 162 * mm], status_col=2))
    else:
        S.append(Paragraph("No per-product warnings or failures were raised.", ss["BodyText"]))

    S += [PageBreak(), Paragraph("5. Full check list", ss["Heading2"])]
    pp = checks[checks["product"] != "ALL"]
    rows = [["Product", "Check", "Status", "Detail"]] + [
        [r.product, r.check, r.status, Paragraph(str(r.detail), small)] for r in pp.itertuples()]
    S.append(table(rows, widths=[28 * mm, 45 * mm, 20 * mm, 162 * mm], status_col=2, font=7))

    hist = cfg.png_dir / "qc_histograms.png"
    if hist.exists():
        S += [PageBreak(), Paragraph("6. Value distributions (clipped products)", ss["Heading2"]),
              Image(str(hist), width=250 * mm, height=250 * mm * 0.62, kind="proportional")]

    S += [Spacer(1, 10), Paragraph("Method and limitations", ss["Heading2"]),
          Paragraph("Statistics are exact at full resolution (block-wise). Percentiles, skewness and kurtosis come from a "
                    "decimated sample. Spikes are pixels that differ from the median of their 5 x 5 neighbourhood by more than the configured "
                    "number of robust standard deviations; they are flagged for inspection, never removed. Range checks assume amplitude products "
                    "(analytic signal, horizontal gradients) are non-negative and tilt is in radians or degrees. "
                    "These automated checks do not replace expert review of line levelling, flight-line artefacts or "
                    "interpolation artefacts.", ss["BodyText"])]
    doc.build(S)


def run_report(cfg, qc):
    meta, stats, checks, status = qc["meta"], qc["stats"], qc["checks"], qc["status"]
    cfg.qc_dir.mkdir(parents=True, exist_ok=True)
    try:
        write_markdown(cfg, meta, stats, checks, status)
    except Exception as exc:  # to_markdown needs 'tabulate'
        log.warning("Markdown QC report skipped (%s) - pip install tabulate to enable it", exc)
    try:
        write_pdf(cfg, meta, stats, checks, status)
        log.info("QC report written: %s", cfg.qc_dir / "QC_report.pdf")
    except ImportError:
        log.warning("reportlab not installed - PDF QC report skipped (pip install reportlab). CSV tables are in %s",
                    cfg.tables_dir)
