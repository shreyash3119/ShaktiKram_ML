#!/usr/bin/env python3
"""
ShaktiKram ML — Model 2 Dataset Inspector
==========================================

Inspects PMData, SoccerMon, REST, and WEEE locally without uploading datasets.

Features:
- Recursive file inventory with sizes and extensions.
- Streaming/chunked CSV profiling (does not load huge CSVs into memory).
- Excel workbook/sheet inspection with bounded previews.
- JSON / JSONL / TSV inspection where practical.
- Header/metadata previews for common text sensor formats.
- Binary and unsupported files are inventoried, not decoded.
- Writes reports under:
    datasets/recovery_performance/_inspection/<DATASET>/

This is an inspection-only script. It does not modify source data.

Run from project root:
    python inspect_model2_datasets.py

Or specify another datasets root:
    python inspect_model2_datasets.py --datasets-root "F:/Projects/ShaktiKram_ML/datasets"

Optional:
    python inspect_model2_datasets.py --only PMData SoccerMon
    python inspect_model2_datasets.py --csv-chunk-rows 50000
    python inspect_model2_datasets.py --hash-files
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import sys
import traceback
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import pandas as pd
except ImportError:
    print("ERROR: pandas is required. Install with: pip install pandas openpyxl")
    raise

try:
    import openpyxl  # noqa: F401
except ImportError:
    openpyxl = None


DATASETS = {
    "PMData": ["PMData", "pmdata"],
    "SoccerMon": ["SoccerMon", "soccermon"],
    "REST": ["REST", "rest"],
    "WEEE": ["WEEE", "weee"],
}

TABLE_EXTENSIONS = {".csv", ".tsv", ".txt"}
EXCEL_EXTENSIONS = {".xlsx", ".xlsm", ".xls"}
JSON_EXTENSIONS = {".json", ".jsonl", ".ndjson"}
TEXT_SENSOR_EXTENSIONS = {".hed", ".hea", ".dat", ".log", ".xml", ".yaml", ".yml"}
SKIP_DIR_NAMES = {".git", "__pycache__", ".ipynb_checkpoints", "_inspection"}
MAX_PREVIEW_ROWS = 8
MAX_PREVIEW_COLS = 60
MAX_TEXT_PREVIEW_LINES = 15
MAX_TEXT_PREVIEW_CHARS = 3000
MAX_UNIQUE_TRACK = 5000


def human_size(num: int) -> str:
    value = float(num)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TB"


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_") or "dataset"


def sha256_file(path: Path, block_size: int = 4 * 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            block = handle.read(block_size)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def find_dataset_folder(root: Path, aliases: list[str]) -> Path | None:
    # Prefer exact folder names, then case-insensitive matches.
    for alias in aliases:
        candidate = root / "recovery_performance" / "raw" / alias
        if candidate.is_dir():
            return candidate

    base = root / "recovery_performance" / "raw"
    if not base.is_dir():
        return None

    alias_set = {a.casefold() for a in aliases}
    for child in base.iterdir():
        if child.is_dir() and child.name.casefold() in alias_set:
            return child
    return None


def inventory_files(folder: Path) -> list[dict[str, Any]]:
    rows = []
    for current, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if d not in SKIP_DIR_NAMES]
        for filename in files:
            path = Path(current) / filename
            try:
                stat = path.stat()
                rel = path.relative_to(folder).as_posix()
                rows.append({
                    "relative_path": rel,
                    "extension": path.suffix.lower() or "[no extension]",
                    "size_bytes": stat.st_size,
                    "size_human": human_size(stat.st_size),
                    "modified_time": datetime.fromtimestamp(
                        stat.st_mtime, tz=timezone.utc
                    ).isoformat(timespec="seconds"),
                })
            except OSError as exc:
                rows.append({
                    "relative_path": str(path),
                    "extension": path.suffix.lower(),
                    "size_bytes": None,
                    "size_human": "ERROR",
                    "modified_time": "",
                    "error": str(exc),
                })
    rows.sort(key=lambda r: r["relative_path"].casefold())
    return rows


def detect_encoding_and_delimiter(path: Path) -> tuple[str, str]:
    encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
    sample = None
    chosen_encoding = "utf-8"
    for encoding in encodings:
        try:
            with path.open("r", encoding=encoding, errors="strict", newline="") as f:
                sample = f.read(65536)
            chosen_encoding = encoding
            break
        except UnicodeDecodeError:
            continue
        except Exception:
            break

    if sample is None:
        with path.open("r", encoding="latin-1", errors="replace", newline="") as f:
            sample = f.read(65536)
        chosen_encoding = "latin-1"

    try:
        dialect = csv.Sniffer().sniff(sample[:20000], delimiters=",\t;|")
        delimiter = dialect.delimiter
    except Exception:
        counts = {d: sample.count(d) for d in [",", "\t", ";", "|"]}
        delimiter = max(counts, key=counts.get)
        if counts[delimiter] == 0:
            delimiter = ","
    return chosen_encoding, delimiter


def update_column_profile(
    profile: dict[str, dict[str, Any]],
    frame: pd.DataFrame,
) -> None:
    for col in frame.columns:
        name = str(col)
        series = frame[col]
        item = profile.setdefault(name, {
            "non_null": 0,
            "null": 0,
            "sample_values": [],
            "value_counts_sample": Counter(),
            "numeric_count": 0,
            "datetime_parse_count": 0,
            "unique_values_sample": set(),
            "unique_overflow": False,
        })

        non_null = series.dropna()
        item["non_null"] += int(non_null.shape[0])
        item["null"] += int(series.isna().sum())

        for value in non_null.head(200).tolist():
            text = str(value)
            if text not in item["sample_values"] and len(item["sample_values"]) < 12:
                item["sample_values"].append(text[:160])
            if len(item["value_counts_sample"]) < 30 or text in item["value_counts_sample"]:
                item["value_counts_sample"][text[:100]] += 1

        numeric = pd.to_numeric(non_null, errors="coerce")
        item["numeric_count"] += int(numeric.notna().sum())

        # A small sample is used for datetime-likeness only; no conversion is written.
        dt_sample = non_null.head(100).astype(str)
        try:
            parsed = pd.to_datetime(dt_sample, errors="coerce", format="mixed")
            item["datetime_parse_count"] += int(parsed.notna().sum())
        except Exception:
            pass

        for value in non_null.head(1000).tolist():
            text = str(value)
            if text in item["unique_values_sample"]:
                continue
            if len(item["unique_values_sample"]) < MAX_UNIQUE_TRACK:
                item["unique_values_sample"].add(text)
            else:
                item["unique_overflow"] = True


def profile_csv(path: Path, chunk_rows: int) -> dict[str, Any]:
    encoding, delimiter = detect_encoding_and_delimiter(path)
    result: dict[str, Any] = {
        "file": str(path),
        "format": "delimited text",
        "encoding": encoding,
        "delimiter_repr": repr(delimiter),
        "status": "ok",
        "rows_scanned": 0,
        "columns": [],
        "column_profile": {},
        "preview": [],
        "warnings": [],
    }

    # First obtain the header and a small preview.
    try:
        preview = pd.read_csv(
            path, sep=delimiter, encoding=encoding, nrows=MAX_PREVIEW_ROWS,
            dtype=str, keep_default_na=False, on_bad_lines="warn"
        )
        result["columns"] = [str(c) for c in preview.columns]
        result["preview"] = preview.iloc[:, :MAX_PREVIEW_COLS].to_dict(orient="records")
    except Exception as exc:
        result["status"] = "preview_error"
        result["warnings"].append(f"Preview read failed: {type(exc).__name__}: {exc}")
        return result

    # Stream through the full file in chunks. Bad rows are warned/skipped by pandas.
    try:
        reader = pd.read_csv(
            path, sep=delimiter, encoding=encoding, chunksize=chunk_rows,
            low_memory=False, on_bad_lines="warn"
        )
        profile: dict[str, dict[str, Any]] = {}
        for chunk in reader:
            result["rows_scanned"] += len(chunk)
            update_column_profile(profile, chunk)
        result["column_profile"] = {
            col: {
                "non_null": val["non_null"],
                "null": val["null"],
                "null_pct": round(
                    100 * val["null"] / max(1, val["null"] + val["non_null"]), 3
                ),
                "numeric_parse_pct": round(
                    100 * val["numeric_count"] / max(1, val["non_null"]), 2
                ),
                "datetime_parse_count_in_samples": val["datetime_parse_count"],
                "unique_values_seen_capped": len(val["unique_values_sample"]),
                "unique_tracking_capped": val["unique_overflow"],
                "sample_values": val["sample_values"],
                "frequent_values_sample": val["value_counts_sample"].most_common(15),
            }
            for col, val in profile.items()
        }
    except Exception as exc:
        result["status"] = "stream_error"
        result["warnings"].append(f"Streaming profile failed: {type(exc).__name__}: {exc}")
    return result


def profile_excel(path: Path) -> dict[str, Any]:
    result: dict[str, Any] = {
        "file": str(path),
        "format": "Excel workbook",
        "status": "ok",
        "sheets": [],
        "warnings": [],
    }
    try:
        if path.suffix.lower() == ".xls":
            xls = pd.ExcelFile(path)
            sheet_names = xls.sheet_names
            for sheet in sheet_names:
                try:
                    preview = pd.read_excel(path, sheet_name=sheet, nrows=MAX_PREVIEW_ROWS, dtype=str)
                    result["sheets"].append({
                        "sheet_name": sheet,
                        "preview_rows_read": len(preview),
                        "columns": [str(c) for c in preview.columns[:MAX_PREVIEW_COLS]],
                        "preview": preview.iloc[:, :MAX_PREVIEW_COLS].fillna("").to_dict(orient="records"),
                    })
                except Exception as exc:
                    result["warnings"].append(f"Sheet {sheet!r}: {type(exc).__name__}: {exc}")
        else:
            if openpyxl is None:
                result["warnings"].append("openpyxl unavailable; install it to inspect .xlsx files.")
                result["status"] = "partial"
                return result
            from openpyxl import load_workbook
            wb = load_workbook(path, read_only=True, data_only=False)
            for ws in wb.worksheets:
                preview_rows = []
                max_cols = min(ws.max_column or 0, MAX_PREVIEW_COLS)
                for row in ws.iter_rows(min_row=1, max_row=MAX_PREVIEW_ROWS, max_col=max_cols, values_only=True):
                    preview_rows.append([None if v is None else str(v)[:160] for v in row])
                result["sheets"].append({
                    "sheet_name": ws.title,
                    "reported_max_row": ws.max_row,
                    "reported_max_column": ws.max_column,
                    "preview": preview_rows,
                })
            wb.close()
    except Exception as exc:
        result["status"] = "error"
        result["warnings"].append(f"{type(exc).__name__}: {exc}")
    return result


def profile_json(path: Path) -> dict[str, Any]:
    result = {"file": str(path), "format": path.suffix.lower(), "status": "ok", "preview": None, "warnings": []}
    try:
        if path.suffix.lower() in {".jsonl", ".ndjson"}:
            samples = []
            with path.open("r", encoding="utf-8", errors="replace") as handle:
                for i, line in enumerate(handle):
                    if i >= MAX_PREVIEW_ROWS:
                        break
                    try:
                        samples.append(json.loads(line))
                    except Exception:
                        samples.append({"_raw_line": line[:500]})
            result["preview"] = samples
        else:
            # Avoid reading very large JSON documents into memory.
            if path.stat().st_size > 100 * 1024 * 1024:
                result["status"] = "metadata_only"
                result["warnings"].append("JSON file >100 MB; content not loaded to avoid high memory use.")
            else:
                with path.open("r", encoding="utf-8", errors="replace") as handle:
                    obj = json.load(handle)
                if isinstance(obj, list):
                    result["preview"] = obj[:MAX_PREVIEW_ROWS]
                    result["top_level_type"] = "list"
                    result["top_level_length"] = len(obj)
                elif isinstance(obj, dict):
                    result["preview"] = {k: v for k, v in list(obj.items())[:30]}
                    result["top_level_type"] = "object"
                    result["top_level_keys"] = list(obj.keys())[:100]
                else:
                    result["preview"] = str(obj)[:1000]
    except Exception as exc:
        result["status"] = "error"
        result["warnings"].append(f"{type(exc).__name__}: {exc}")
    return result


def profile_text_sensor(path: Path) -> dict[str, Any]:
    result = {
        "file": str(path),
        "format": "text/sensor candidate",
        "status": "ok",
        "preview_lines": [],
        "warnings": [],
    }
    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            for i, line in enumerate(handle):
                if i >= MAX_TEXT_PREVIEW_LINES:
                    break
                result["preview_lines"].append(line.rstrip("\r\n")[:500])
        result["preview_char_count"] = sum(len(x) for x in result["preview_lines"])
    except Exception as exc:
        result["status"] = "error"
        result["warnings"].append(f"{type(exc).__name__}: {exc}")
    return result


def classify_and_profile(path: Path, chunk_rows: int) -> dict[str, Any] | None:
    ext = path.suffix.lower()
    if ext in TABLE_EXTENSIONS:
        # .txt can be prose/readme rather than a table. Profile only if it looks delimited.
        if ext == ".txt":
            try:
                sample = path.read_text(encoding="utf-8", errors="replace")[:10000]
                if not any(d in sample for d in [",", "\t", ";", "|"]):
                    return profile_text_sensor(path)
            except Exception:
                pass
        return profile_csv(path, chunk_rows)
    if ext in EXCEL_EXTENSIONS:
        return profile_excel(path)
    if ext in JSON_EXTENSIONS:
        return profile_json(path)
    if ext in TEXT_SENSOR_EXTENSIONS:
        return profile_text_sensor(path)
    return None


def write_dataset_report(
    dataset_name: str,
    folder: Path,
    out_dir: Path,
    chunk_rows: int,
    do_hash: bool,
) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    inventory = inventory_files(folder)
    pd.DataFrame(inventory).to_csv(out_dir / "file_inventory.csv", index=False)

    ext_counts = Counter(row["extension"] for row in inventory)
    total_bytes = sum(row.get("size_bytes") or 0 for row in inventory)
    report: dict[str, Any] = {
        "dataset": dataset_name,
        "source_folder": str(folder),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "file_count": len(inventory),
        "total_size_bytes": total_bytes,
        "total_size_human": human_size(total_bytes),
        "extension_counts": dict(ext_counts),
        "files": [],
        "notes": [
            "Inspection only: source files were not modified.",
            "CSV profiling is streamed in chunks. Reported row count is the number of rows successfully parsed by pandas.",
            "CSV bad-line warnings/errors should be reviewed; skipped malformed lines may mean parsed row count differs from physical line count.",
            "Unique counts are bounded/sample-based, not guaranteed exact distinct counts.",
            "Numeric parse percentages are heuristic and do not imply a field's semantic unit.",
            "Large binary/sensor files are inventoried but not decoded unless their extension is explicitly supported.",
        ],
    }

    for index, row in enumerate(inventory, start=1):
        path = folder / Path(row["relative_path"])
        ext = path.suffix.lower()
        file_info: dict[str, Any] = {
            "relative_path": row["relative_path"],
            "extension": ext or "[no extension]",
            "size_bytes": row.get("size_bytes"),
            "size_human": row.get("size_human"),
        }
        if do_hash:
            try:
                file_info["sha256"] = sha256_file(path)
            except Exception as exc:
                file_info["sha256_error"] = str(exc)

        try:
            details = classify_and_profile(path, chunk_rows)
            if details is not None:
                # Keep paths relative in the JSON report.
                details["file"] = row["relative_path"]
                file_info["inspection"] = details
            else:
                file_info["inspection"] = {
                    "status": "inventory_only",
                    "reason": "Unsupported or binary format; not decoded by this general inspector.",
                }
        except Exception as exc:
            file_info["inspection"] = {
                "status": "unexpected_error",
                "error": f"{type(exc).__name__}: {exc}",
                "traceback": traceback.format_exc(limit=3),
            }
        report["files"].append(file_info)
        print(f"[{dataset_name}] {index}/{len(inventory)} {row['relative_path']}")

    json_path = out_dir / "inspection_report.json"
    with json_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False, default=str)

    # Human-readable concise summary.
    lines = [
        f"DATASET: {dataset_name}",
        f"Source folder: {folder}",
        f"Generated (UTC): {report['generated_at_utc']}",
        f"Files: {len(inventory)}",
        f"Total size: {human_size(total_bytes)}",
        "",
        "FILE COUNTS BY EXTENSION:",
    ]
    for ext, count in sorted(ext_counts.items()):
        lines.append(f"  {ext}: {count}")
    lines += ["", "INSPECTION RESULTS:"]
    for file_info in report["files"]:
        inspection = file_info.get("inspection", {})
        status = inspection.get("status", "not_inspected")
        lines.append(
            f"- {file_info['relative_path']} | {file_info['size_human']} | {status}"
        )
        for warning in inspection.get("warnings", []):
            lines.append(f"    WARNING: {warning}")
    lines += ["", "IMPORTANT NOTES:"] + [f"- {note}" for note in report["notes"]]

    (out_dir / "inspection_summary.txt").write_text("\n".join(lines), encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect ShaktiKram Model 2 datasets locally.")
    parser.add_argument(
        "--datasets-root",
        default=None,
        help="Path to the datasets folder. Defaults to ./datasets relative to this script.",
    )
    parser.add_argument(
        "--only",
        nargs="+",
        choices=list(DATASETS.keys()),
        help="Inspect only selected datasets, e.g. --only PMData WEEE",
    )
    parser.add_argument(
        "--csv-chunk-rows",
        type=int,
        default=100_000,
        help="Rows per CSV chunk (default: 100000). Lower this if RAM is limited.",
    )
    parser.add_argument(
        "--hash-files",
        action="store_true",
        help="Calculate SHA-256 for every file. This reads all bytes and can take a long time for multi-GB datasets.",
    )
    args = parser.parse_args()

    script_dir = Path(__file__).resolve().parent
    datasets_root = Path(args.datasets_root).expanduser() if args.datasets_root else script_dir / "datasets"
    datasets_root = datasets_root.resolve()

    if not datasets_root.is_dir():
        print(f"ERROR: datasets root does not exist: {datasets_root}")
        return 2

    chosen = args.only or list(DATASETS.keys())
    base_out = datasets_root / "recovery_performance" / "_inspection"
    base_out.mkdir(parents=True, exist_ok=True)

    overall = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "datasets_root": str(datasets_root),
        "datasets": {},
    }

    for name in chosen:
        folder = find_dataset_folder(datasets_root, DATASETS[name])
        if folder is None:
            print(f"[{name}] NOT FOUND under {datasets_root / 'recovery_performance' / 'raw'}")
            overall["datasets"][name] = {"status": "not_found"}
            continue

        output = base_out / safe_name(name)
        try:
            result = write_dataset_report(name, folder, output, args.csv_chunk_rows, args.hash_files)
            overall["datasets"][name] = {
                "status": "completed",
                "source_folder": str(folder),
                "file_count": result["file_count"],
                "total_size_human": result["total_size_human"],
                "report_folder": str(output),
            }
            print(f"\n[{name}] Report saved to: {output}\n")
        except Exception as exc:
            overall["datasets"][name] = {
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
            }
            print(f"[{name}] FAILED: {type(exc).__name__}: {exc}")

    with (base_out / "all_datasets_summary.json").open("w", encoding="utf-8") as handle:
        json.dump(overall, handle, indent=2, ensure_ascii=False)

    print("\nInspection finished.")
    print(f"Combined summary: {base_out / 'all_datasets_summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
