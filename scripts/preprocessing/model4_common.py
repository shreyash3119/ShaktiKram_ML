"""Shared Model 4 CLI and transactional publication of one dataset's staged outputs."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import tempfile
import uuid

from model3_common import ROOT, require, sha256, write_csv, write_json

BASE = ROOT / "datasets/body_composition"


def arguments(description, dataset):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--raw-dir", type=Path, default=BASE / "raw")
    parser.add_argument("--output-dir", type=Path, default=BASE / "processed" / dataset)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def tree_files(root):
    """Inventory relative paths; never descend into a link or junction."""
    files = set()
    for child in root.iterdir():
        require(not child.is_symlink() and not os.path.isjunction(child), f"Linked entry: {child}")
        if child.is_file():
            files.add(child.relative_to(root).as_posix())
        elif child.is_dir():
            files.update(f"{child.name}/{name}" for name in tree_files(child))
        else:
            raise ValueError(f"Unexpected entry: {child}")
    return files


@contextmanager
def staging(parent):
    stage = parent / f".model4-{uuid.uuid4().hex}"
    stage.mkdir(mode=0o770 if os.name == "nt" else 0o700)
    try:
        yield stage
    finally:
        if stage.exists():
            shutil.rmtree(stage)


def publish(args, dataset, transform):
    raw, output = args.raw_dir.resolve(), args.output_dir.resolve()
    require(raw.is_dir(), f"Missing raw directory: {raw}")
    require(not args.output_dir.is_symlink() and not os.path.isjunction(args.output_dir)
            and not os.path.ismount(output), f"Invalid output directory: {output}")
    for protected in (raw, *((ROOT / "datasets").glob("*/raw"))):
        protected = protected.resolve()
        require(not (output.is_relative_to(protected) or protected.is_relative_to(output)),
                f"Output overlaps raw storage: {protected}")
    if args.dry_run:
        with staging(Path(tempfile.gettempdir())) as stage:
            transform(raw, stage)
        print("Dry run complete. Temporary outputs discarded.")
        return
    output.parent.mkdir(parents=True, exist_ok=True)
    lock = output.with_name(f".{output.name}.lock")
    with lock.open("x") as stream:
        stream.write(str(os.getpid()))
    try:
        if output.exists():
            require(output.is_dir(), f"Expected output directory: {output}")
            if any(output.iterdir()):
                require(args.overwrite, f"Output exists: {output}; use --overwrite for a previous run")
                existing = tree_files(output)
                require("preprocessing_report.json" in existing, "Previous run report missing")
                prior = json.loads((output / "preprocessing_report.json").read_bytes())
                require(prior.get("dataset") == dataset and prior.get("complete") is True
                        and existing == set(prior["artifacts"]) | {"preprocessing_report.json"},
                        "Previous output contains unrelated files or lacks a complete run manifest")
        with staging(output.parent) as stage:
            transform(raw, stage)
            backup = output.with_name(f".{output.name}.{uuid.uuid4().hex}.previous")
            if output.exists():
                # Include directories in the allowlist to protect unrelated empty folders.
                require(all((stage / p.relative_to(output)).is_dir() == p.is_dir()
                            and (stage / p.relative_to(output)).exists() for p in output.rglob("*")),
                        "Existing output contains unrelated entries")
                output.rename(backup)
            try:
                stage.rename(output)
            except BaseException:
                if backup.exists():
                    backup.rename(output)
                raise
            if backup.exists():
                shutil.rmtree(backup)
        print(f"Published to {output}")
    finally:
        lock.unlink()
