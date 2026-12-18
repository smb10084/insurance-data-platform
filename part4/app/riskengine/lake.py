"""Data lake helpers: local folders mirror the ADLS Gen2 containers used in Parts II and III.

    <LAKE_ROOT>/bronze/<source>/ingest_date=YYYY-MM-DD/<file>   raw and immutable
    <LAKE_ROOT>/silver/...                                     cleaned, conformed (CSV + Parquet)
    <LAKE_ROOT>/gold/...                                       model-ready features, models, proposals

The catalog (DataAsset.StorageURI) keeps the abfss:// URI, so the same rows are valid on Azure and locally.
"""
import hashlib
import os
from pathlib import Path
from django.conf import settings

ACCOUNT = "insdatalake"


def root() -> Path:
    return Path(settings.LAKE_ROOT)


def uri_for(path: Path) -> str:
    rel = Path(path).resolve().relative_to(root().resolve())
    zone, rest = rel.parts[0], "/".join(rel.parts[1:])
    return f"abfss://{zone}@{ACCOUNT}.dfs.core.windows.net/{rest}"


def path_for(uri: str) -> Path:
    head, rest = uri.split("://", 1)[1].split("/", 1)
    zone = head.split("@")[0]
    return root() / zone / rest.split("#")[0]


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure(*parts) -> Path:
    p = root().joinpath(*parts)
    p.mkdir(parents=True, exist_ok=True)
    return p


def bronze_files():
    """Every landed file in the bronze zone: (source folder, ingest date, path)."""
    b = root() / "bronze"
    for src in sorted(p for p in b.iterdir() if p.is_dir()):
        for part in sorted(p for p in src.iterdir() if p.is_dir() and p.name.startswith("ingest_date=")):
            for f in sorted(part.iterdir()):
                if f.is_file() and not f.name.startswith("."):
                    yield src.name, part.name.split("=", 1)[1], f
