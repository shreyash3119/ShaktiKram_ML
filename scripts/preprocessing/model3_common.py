"""Small shared Phase C file, integrity and publication routines for Model 3."""

import csv
import hashlib
import json
import os
import shutil
import tempfile
import uuid
from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "datasets/muscle_development"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory(raw):
    return {p.relative_to(raw).as_posix(): sha256(p)
            for p in sorted(raw.rglob("*")) if p.is_file()}


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        writer.writerows(rows)


def write_json(path, value):
    with path.open("w", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)


def add_arguments(parser, dataset):
    parser.add_argument("--raw-dir", type=Path, default=BASE / "raw" / dataset)
    parser.add_argument("--output-dir", type=Path, default=BASE / "processed" / dataset)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")


@contextmanager
def staging_directory(parent):
    # Inherit the parent's ACL on Windows, including on managed project drives.
    path = parent / f".model3-{uuid.uuid4().hex}"
    path.mkdir(mode=0o770 if os.name == "nt" else 0o700)
    try:
        yield path
    finally:
        if path.exists():
            shutil.rmtree(path)


def staged_run(args, dataset, transform):
    raw, output = args.raw_dir.resolve(), args.output_dir.resolve()
    require(raw.is_dir(), f"Missing source directory: {raw}")
    require(not args.output_dir.is_symlink() and not os.path.ismount(output),
            f"Invalid output directory: {output}")
    for protected in (raw, (BASE / "raw").resolve()):
        require(not (protected.is_relative_to(output) or output.is_relative_to(protected)),
                f"Output overlaps protected inputs: {output}")
    if args.dry_run:
        with staging_directory(Path(tempfile.gettempdir())) as stage:
            transform(raw, stage)
        print("Dry run complete.")
        return

    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name("." + output.name + ".lock")
    with lock.open("x") as stream:
        stream.write(str(os.getpid()))
    try:
        existed = output.exists()
        if existed:
            require(output.is_dir() and (args.overwrite or not any(output.iterdir())),
                    f"Output exists: {output}. Use --overwrite to replace a prior run.")
            if any(output.iterdir()):
                report = output / "preprocessing_report.json"
                require(report.is_file() and not report.is_symlink(),
                        "Output lacks a previous preprocessing report")
                with report.open(encoding="utf-8") as stream:
                    require(json.load(stream).get("dataset") == dataset,
                            "Previous output belongs to a different dataset")
        with staging_directory(output.parent) as stage:
            transform(raw, stage)
            backup = output.with_name(f".{output.name}.{uuid.uuid4().hex}.previous")
            if existed:
                require(all(p.is_file() and not p.is_symlink() and (stage / p.name).is_file()
                            for p in output.iterdir()), "Output contains unrelated entries")
                output.rename(backup)
            try:
                stage.rename(output)
            except BaseException:
                if existed:
                    backup.rename(output)
                raise
            if existed:
                shutil.rmtree(backup)
        print(f"Published to {output}")
    finally:
        lock.unlink()
