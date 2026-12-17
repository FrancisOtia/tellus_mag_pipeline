"""Step 1 - organise the already-downloaded data: copy into data/raw and validate file presence."""
import shutil
from pathlib import Path

import pandas as pd

from .utils import log


def find_products(directory, products):
    """Match expected product file names (case-insensitive) inside `directory`."""
    directory = Path(directory)
    lower = {p.name.lower(): p for p in directory.iterdir() if p.is_file()} if directory.is_dir() else {}
    found, missing = {}, []
    for key, spec in products.items():
        p = lower.get(spec["file"].lower())
        if p is not None:
            found[key] = p
        else:
            missing.append(spec["file"])
    return found, missing


def stage_raw(cfg):
    """Copy every file from the input folder to data/raw (never modifies the originals)."""
    src_dir = Path(cfg.input_dir)
    if not src_dir.is_dir():
        raise FileNotFoundError(
            f"Input folder not found: {src_dir}\n"
            "Set it with  --input <folder>  or edit input_dir in config.py")
    cfg.raw_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for f in sorted(src_dir.iterdir()):
        if not f.is_file():
            continue
        dest = cfg.raw_dir / f.name
        if dest.exists() and dest.stat().st_size == f.stat().st_size:
            status = "already present"
        else:
            shutil.copy2(f, dest)
            status = "copied"
        rows.append(dict(file=f.name, size_mb=round(f.stat().st_size / 1e6, 2), status=status))
    df = pd.DataFrame(rows)
    cfg.tables_dir.mkdir(parents=True, exist_ok=True)
    df.to_csv(cfg.tables_dir / "data_manifest.csv", index=False)
    log.info("Staged %d files into %s", len(df), cfg.raw_dir)
    return cfg.raw_dir


def resolve_source_dir(cfg, products):
    """Folder the later steps read from: data/raw if it holds the products, else the input folder."""
    if cfg.stage_raw:
        found, _ = find_products(cfg.raw_dir, products)
        if found:
            return cfg.raw_dir
    return Path(cfg.input_dir)
