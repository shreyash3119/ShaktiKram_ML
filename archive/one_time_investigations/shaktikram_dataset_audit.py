#!/usr/bin/env python3
"""
ShaktiKram ML dataset file-level auditor.

Scans:
    <dataset_root>/<model_folder>/raw/**

Supported data formats:
    .xlsx, .xlsm, .csv, .json, .xpt

Outputs (by default in <dataset_root>/_audit_reports):
    dataset_registry.csv       One row per file/table/sheet
    column_audit.csv           One row per column, with type/missing/date details
    documentation_files.csv    README, licence, protocol and similar files
    audit_errors.csv           Files/tables that could not be inspected

The script is read-only with respect to the raw dataset files.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import traceback
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

import pandas as pd


SUPPORTED_DATA = {".xlsx", ".xlsm", ".csv", ".json", ".xpt"}
DOC_HINTS = (
    "readme", "licen", "copying", "citation", "protocol", "method",
    "documentation", "data dictionary", "codebook", "description",
)
DATE_NAME_HINTS = (
    "date", "datetime", "timestamp", "time_stamp", "visit_day",
    "measurement_day", "test_day", "session_date",
)


def safe_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).replace("\x00", "").strip()


def relative_to_root(path: Path, root: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def dataset_name_for(path: Path, raw_dir: Path) -> str:
    """Use the first directory beneath raw as the dataset name, if present."""
    try:
        rel = path.relative_to(raw_dir)
        return rel.parts[0] if len(rel.parts) > 1 else raw_dir.parent.name
    except ValueError:
        return raw_dir.parent.name


def is_documentation_file(path: Path) -> bool:
    name = path.name.lower()
    suffix = path.suffix.lower()
    if suffix in {".md", ".txt", ".pdf", ".doc", ".docx", ".rtf"}:
        return True
    return any(hint in name for hint in DOC_HINTS)


def type_summary(series: pd.Series) -> str:
    """Return a concise pandas dtype plus observed value-type summary."""
    dtype = str(series.dtype)
    if series.empty:
        return dtype
    observed = series.dropna()
    if observed.empty:
        return dtype
    if pd.api.types.is_object_dtype(series.dtype) or pd.api.types.is_string_dtype(series.dtype):
        examples = Counter(type(v).__name__ for v in observed.head(500))
        kinds = ",".join(sorted(examples.keys()))
        return f"{dtype} [{kinds}]"
    return dtype


def date_stats(series: pd.Series, column_name: str) -> tuple[bool, str, str, str]:
    """
    Detect likely date columns from names or values.
    Returns (is_date, min, max, method).
    """
    name_suggests_date = any(h in column_name.lower() for h in DATE_NAME_HINTS)
    if pd.api.types.is_datetime64_any_dtype(series.dtype):
        parsed = pd.to_datetime(series, errors="coerce")
        method = "datetime dtype"
    elif name_suggests_date:
        # Avoid treating numeric fields such as 'time_seconds' as calendar dates.
        if pd.api.types.is_numeric_dtype(series.dtype) and not any(
            h in column_name.lower() for h in ("date", "timestamp", "datetime")
        ):
            return False, "", "", ""
        parsed = pd.to_datetime(series, errors="coerce")
        method = "date-like column name"
    else:
        return False, "", "", ""

    valid = parsed.dropna()
    if valid.empty:
        return True, "", "", method + "; no parseable values"
    return True, valid.min().isoformat(), valid.max().isoformat(), method


def column_records(
    frame: pd.DataFrame,
    source_file: Path,
    table_name: str,
    dataset_name: str,
    root: Path,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    row_count = len(frame)
    for col in frame.columns:
        series = frame[col]
        missing = int(series.isna().sum())
        non_missing = row_count - missing
        missing_pct = (missing / row_count * 100.0) if row_count else 0.0
        is_date, date_min, date_max, date_method = date_stats(series, str(col))
        records.append({
            "model_folder": source_file.parent.parent.name if source_file.parent.name == "raw" else "",
            "dataset": dataset_name,
            "table_or_sheet": table_name,
            "file_name": source_file.name,
            "relative_file_path": relative_to_root(source_file, root),
            "column_name": safe_text(col),
            "pandas_dtype": str(series.dtype),
            "observed_value_types": type_summary(series),
            "row_count": row_count,
            "missing_count": missing,
            "missing_percent": round(missing_pct, 3),
            "non_missing_count": non_missing,
            "is_date_column": is_date,
            "date_min": date_min,
            "date_max": date_max,
            "date_detection_method": date_method,
        })
    return records


def frame_summary(
    frame: pd.DataFrame,
    source_file: Path,
    table_name: str,
    dataset_name: str,
    root: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    row_count, column_count = frame.shape
    registry_row = {
        "model_folder": source_file.parent.parent.name if source_file.parent.name == "raw" else "",
        "dataset": dataset_name,
        "table_or_sheet": table_name,
        "file_name": source_file.name,
        "relative_file_path": relative_to_root(source_file, root),
        "format": source_file.suffix.lower().lstrip("."),
        "row_count": row_count,
        "column_count": column_count,
        "column_names": " | ".join(safe_text(c) for c in frame.columns),
        "inspection_status": "success",
        "notes": "",
    }
    return registry_row, column_records(frame, source_file, table_name, dataset_name, root)


def inspect_csv(path: Path, dataset: str, root: Path, chunksize: int):
    """Read CSV incrementally so large files do not need to fit in memory."""
    registry: dict[str, Any] | None = None
    column_acc: dict[str, dict[str, Any]] = {}
    total_rows = 0
    try:
        for chunk in pd.read_csv(path, chunksize=chunksize, low_memory=False):
            if registry is None:
                registry = {
                    "model_folder": path.parent.parent.name if path.parent.name == "raw" else "",
                    "dataset": dataset,
                    "table_or_sheet": "CSV",
                    "file_name": path.name,
                    "relative_file_path": relative_to_root(path, root),
                    "format": "csv",
                    "row_count": 0,
                    "column_count": len(chunk.columns),
                    "column_names": " | ".join(safe_text(c) for c in chunk.columns),
                    "inspection_status": "success",
                    "notes": f"Read in chunks of up to {chunksize} rows",
                }
                for col in chunk.columns:
                    column_acc[str(col)] = {
                        "dtype_set": set(),
                        "type_set": set(),
                        "missing": 0,
                        "non_missing": 0,
                        "date_min": None,
                        "date_max": None,
                        "date_method": "",
                        "is_date": False,
                    }

            total_rows += len(chunk)
            for col in chunk.columns:
                key = str(col)
                series = chunk[col]
                acc = column_acc[key]
                acc["dtype_set"].add(str(series.dtype))
                acc["type_set"].update(type(v).__name__ for v in series.dropna().head(500))
                acc["missing"] += int(series.isna().sum())
                acc["non_missing"] += int(series.notna().sum())

                is_date, dmin, dmax, method = date_stats(series, key)
                if is_date:
                    acc["is_date"] = True
                    acc["date_method"] = method
                    if dmin:
                        acc["date_min"] = min(filter(None, [acc["date_min"], dmin]))
                    if dmax:
                        acc["date_max"] = max(filter(None, [acc["date_max"], dmax]))

        if registry is None:
            # Empty CSV: still attempt to read its header.
            empty = pd.read_csv(path, nrows=0)
            registry = {
                "model_folder": path.parent.parent.name if path.parent.name == "raw" else "",
                "dataset": dataset,
                "table_or_sheet": "CSV",
                "file_name": path.name,
                "relative_file_path": relative_to_root(path, root),
                "format": "csv",
                "row_count": 0,
                "column_count": len(empty.columns),
                "column_names": " | ".join(safe_text(c) for c in empty.columns),
                "inspection_status": "success",
                "notes": "Empty CSV or header-only CSV",
            }
            for col in empty.columns:
                column_acc[str(col)] = {
                    "dtype_set": {str(empty[col].dtype)}, "type_set": set(),
                    "missing": 0, "non_missing": 0, "date_min": None,
                    "date_max": None, "date_method": "", "is_date": False,
                }

        registry["row_count"] = total_rows
        cols = []
        for col, acc in column_acc.items():
            total = acc["missing"] + acc["non_missing"]
            cols.append({
                "model_folder": registry["model_folder"],
                "dataset": dataset,
                "table_or_sheet": "CSV",
                "file_name": path.name,
                "relative_file_path": relative_to_root(path, root),
                "column_name": col,
                "pandas_dtype": " | ".join(sorted(acc["dtype_set"])),
                "observed_value_types": " | ".join(sorted(acc["type_set"])),
                "row_count": total_rows,
                "missing_count": acc["missing"],
                "missing_percent": round(acc["missing"] / total * 100, 3) if total else 0.0,
                "non_missing_count": acc["non_missing"],
                "is_date_column": acc["is_date"],
                "date_min": acc["date_min"] or "",
                "date_max": acc["date_max"] or "",
                "date_detection_method": acc["date_method"],
            })
        return [registry], cols, []
    except Exception as exc:
        return [], [], [error_record(path, "CSV", exc, root)]


def json_to_frames(path: Path) -> list[tuple[str, pd.DataFrame]]:
    with path.open("r", encoding="utf-8-sig") as f:
        obj = json.load(f)

    frames: list[tuple[str, pd.DataFrame]] = []
    if isinstance(obj, list):
        frames.append(("JSON", pd.json_normalize(obj)))
    elif isinstance(obj, dict):
        # Preserve top-level scalar fields as a one-row table, and normalize
        # top-level lists of records as separate tables.
        scalar_fields = {k: v for k, v in obj.items() if not isinstance(v, (list, dict))}
        if scalar_fields:
            frames.append(("JSON_root_scalars", pd.DataFrame([scalar_fields])))
        found_list = False
        for key, value in obj.items():
            if isinstance(value, list):
                found_list = True
                try:
                    frames.append((f"JSON:{key}", pd.json_normalize(value)))
                except Exception:
                    frames.append((f"JSON:{key}", pd.DataFrame({"value": value})))
        if not found_list and not scalar_fields:
            frames.append(("JSON", pd.json_normalize(obj)))
        elif not found_list and scalar_fields:
            nested = {k: v for k, v in obj.items() if isinstance(v, dict)}
            if nested:
                frames.append(("JSON_nested_objects", pd.json_normalize(nested)))
    else:
        frames.append(("JSON", pd.DataFrame({"value": [obj]})))
    return frames


def error_record(path: Path, table_name: str, exc: Exception, root: Path):
    return {
        "file_name": path.name,
        "relative_file_path": relative_to_root(path, root),
        "table_or_sheet": table_name,
        "error_type": type(exc).__name__,
        "error_message": safe_text(exc),
    }


def inspect_file(path: Path, raw_dir: Path, root: Path, chunksize: int):
    dataset = dataset_name_for(path, raw_dir)
    suffix = path.suffix.lower()

    if suffix == ".csv":
        return inspect_csv(path, dataset, root, chunksize)

    registry_rows: list[dict[str, Any]] = []
    column_rows: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    try:
        if suffix in {".xlsx", ".xlsm"}:
            # Inspect every worksheet independently.
            excel = pd.ExcelFile(path)
            for sheet in excel.sheet_names:
                try:
                    frame = pd.read_excel(path, sheet_name=sheet)
                    reg, cols = frame_summary(frame, path, sheet, dataset, root)
                    registry_rows.append(reg)
                    column_rows.extend(cols)
                except Exception as exc:
                    errors.append(error_record(path, sheet, exc, root))

        elif suffix == ".json":
            for table_name, frame in json_to_frames(path):
                reg, cols = frame_summary(frame, path, table_name, dataset, root)
                registry_rows.append(reg)
                column_rows.extend(cols)

        elif suffix == ".xpt":
            frame = pd.read_sas(path, format="xport", encoding="utf-8")
            reg, cols = frame_summary(frame, path, "XPT", dataset, root)
            registry_rows.append(reg)
            column_rows.extend(cols)

    except Exception as exc:
        errors.append(error_record(path, suffix.lstrip(".").upper(), exc, root))

    return registry_rows, column_rows, errors


def main():
    parser = argparse.ArgumentParser(
        description="Audit ShaktiKram ML raw datasets and create CSV inventories."
    )
    parser.add_argument(
        "--root",
        default=r"F:\Projects\ShaktiKram_ML\datasets",
        help="Dataset root folder (default: F:\\Projects\\ShaktiKram_ML\\datasets)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Report folder (default: <root>\\_audit_reports)",
    )
    parser.add_argument(
        "--chunksize",
        type=int,
        default=100_000,
        help="CSV rows per processing chunk (default: 100000)",
    )
    args = parser.parse_args()

    root = Path(args.root).expanduser().resolve()
    output_dir = Path(args.output).expanduser().resolve() if args.output else root / "_audit_reports"

    if not root.exists() or not root.is_dir():
        print(f"ERROR: Dataset root does not exist or is not a directory:\n{root}", file=sys.stderr)
        sys.exit(2)

    raw_dirs = sorted(p for p in root.glob("*/raw") if p.is_dir())
    if not raw_dirs:
        print(f"ERROR: No model raw folders found under:\n{root}", file=sys.stderr)
        sys.exit(2)

    output_dir.mkdir(parents=True, exist_ok=True)

    registry_rows: list[dict[str, Any]] = []
    column_rows: list[dict[str, Any]] = []
    error_rows: list[dict[str, Any]] = []
    documentation_rows: list[dict[str, Any]] = []

    print(f"Dataset root: {root}")
    print(f"Report folder: {output_dir}")
    print(f"Found {len(raw_dirs)} raw folders.\n")

    for raw_dir in raw_dirs:
        model_name = raw_dir.parent.name
        print(f"[MODEL] {model_name}")

        files = sorted(p for p in raw_dir.rglob("*") if p.is_file())
        data_files = [p for p in files if p.suffix.lower() in SUPPORTED_DATA]
        docs = [p for p in files if is_documentation_file(p)]

        for path in docs:
            documentation_rows.append({
                "model_folder": model_name,
                "dataset": dataset_name_for(path, raw_dir),
                "file_name": path.name,
                "relative_file_path": relative_to_root(path, root),
                "extension": path.suffix.lower(),
                "size_bytes": path.stat().st_size,
            })

        print(f"  Data files: {len(data_files)} | Documentation-like files: {len(docs)}")

        for index, path in enumerate(data_files, start=1):
            print(f"  [{index}/{len(data_files)}] {path.name}")
            regs, cols, errs = inspect_file(path, raw_dir, root, args.chunksize)
            registry_rows.extend(regs)
            column_rows.extend(cols)
            error_rows.extend(errs)

    registry_df = pd.DataFrame(registry_rows)
    columns_df = pd.DataFrame(column_rows)
    docs_df = pd.DataFrame(documentation_rows)
    errors_df = pd.DataFrame(error_rows)

    # Stable output schemas, including headers when no rows were found.
    registry_cols = [
        "model_folder", "dataset", "table_or_sheet", "file_name",
        "relative_file_path", "format", "row_count", "column_count",
        "column_names", "inspection_status", "notes",
    ]
    column_cols = [
        "model_folder", "dataset", "table_or_sheet", "file_name",
        "relative_file_path", "column_name", "pandas_dtype",
        "observed_value_types", "row_count", "missing_count",
        "missing_percent", "non_missing_count", "is_date_column",
        "date_min", "date_max", "date_detection_method",
    ]
    doc_cols = [
        "model_folder", "dataset", "file_name", "relative_file_path",
        "extension", "size_bytes",
    ]
    error_cols = [
        "file_name", "relative_file_path", "table_or_sheet",
        "error_type", "error_message",
    ]

    registry_df.reindex(columns=registry_cols).to_csv(
        output_dir / "dataset_registry.csv", index=False, encoding="utf-8-sig"
    )
    columns_df.reindex(columns=column_cols).to_csv(
        output_dir / "column_audit.csv", index=False, encoding="utf-8-sig"
    )
    docs_df.reindex(columns=doc_cols).to_csv(
        output_dir / "documentation_files.csv", index=False, encoding="utf-8-sig"
    )
    errors_df.reindex(columns=error_cols).to_csv(
        output_dir / "audit_errors.csv", index=False, encoding="utf-8-sig"
    )

    print("\nAUDIT COMPLETE")
    print(f"Files inspected successfully: {len(registry_rows)} table/sheet records")
    print(f"Column records: {len(column_rows)}")
    print(f"Documentation files listed: {len(documentation_rows)}")
    print(f"Errors: {len(error_rows)}")
    print("\nReports:")
    for name in (
        "dataset_registry.csv",
        "column_audit.csv",
        "documentation_files.csv",
        "audit_errors.csv",
    ):
        print(f"  {output_dir / name}")


if __name__ == "__main__":
    main()
