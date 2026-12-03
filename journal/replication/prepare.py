"""Rebuild the primary study cohorts from the versioned source tables."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

import numpy as np

from data import PAPER, ROOT, RUNS, SOURCE_ROOT, WINDOWS, design, digest, load

EURO_ZIP_SHA = "5123ed800fbe8e7fc911d4812994532d5e6c7c426e354e9f435b67d8e2e7d89d"
EURO_MEMBERS = {
    "VERSION", "README.md", "checksums.sha256", "data/europlatano.tsv",
    "docs/VARIABLE_DICTIONARY.md", "docs/PREPROCESSING_NOTES.md",
}
MODULES = {"europlatano": "data", "energigran": "energy_data"}


def run_module(root, module, stage):
    environment = {key: value for key, value in os.environ.items()
                   if key not in ("PYTHONPATH", "PYTHONHOME")}
    environment.update(OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    print("Running", module, stage, flush=True)
    subprocess.run([sys.executable, "-m", module, stage], cwd=root, env=environment, check=True)


def verify_cohort(design_dir, record):
    pairs = load(design_dir / "pairs.npz")
    if len(pairs["y"]) != record["pair_count"] or pairs["source_sha256"].item() != record["source_sha256"]:
        raise ValueError(f"Unexpected size or source of the paired cohort: {design_dir}")
    for window, partitions in record["windows"].items():
        fold = load(design_dir / f"fold_{window}.npz")
        for name, expected in partitions.items():
            rows = np.ascontiguousarray(fold[name], dtype="<i8")
            if (len(rows), sha256(rows.tobytes()).hexdigest()) != (expected["n"], expected["row_id_sha256"]):
                raise ValueError(f"Partition mismatch: {design_dir} {window} {name}")


def stage_europlatano(archive, target):
    if digest(archive) != EURO_ZIP_SHA:
        raise ValueError("Expected the Europlátano v1.0.0 ZIP with the documented SHA-256.")
    with ZipFile(archive) as source:
        if sorted(source.namelist()) != sorted(EURO_MEMBERS):
            raise ValueError("Unexpected Europlátano ZIP contents")
        for member in sorted(EURO_MEMBERS):
            destination = target / member
            destination.parent.mkdir(parents=True, exist_ok=True)
            with source.open(member) as input_file, destination.open("wb") as output_file:
                shutil.copyfileobj(input_file, output_file)


def stage_infecar(source, target, expected_hash):
    if digest(source) != expected_hash:
        raise ValueError("Expected the authorised Energigran v1.0.0 TSV with the documented SHA-256.")
    metadata = PAPER / "energigran/inputs/energigran"
    for line in (metadata / "checksums.sha256").read_text().splitlines():
        _, member = line.split(maxsplit=1)
        destination = target / member
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source if member == "data/energigran.tsv" else metadata / member, destination)
    shutil.copyfile(metadata / "checksums.sha256", target / "checksums.sha256")


def prepare(sources):
    if SOURCE_ROOT == PAPER:
        raise ValueError("Prepare from pipeline.py to isolate rebuilt source inputs from the repository.")
    reference = json.loads((ROOT / "design-manifest.json").read_text())
    for case in WINDOWS:
        record = reference[case]
        folds = RUNS / "data" / case
        have_reserve_source = (case != "europlatano" or (folds / "2026.npz").exists()
                               or (SOURCE_ROOT / case / "results/design/pairs.npz").exists())
        if have_reserve_source and all((folds / (window + ".npz")).is_file() for window in WINDOWS[case]):
            print(f"{case}: prepared cohorts already present", flush=True)
            continue
        source = sources[case]
        if not source.is_file():
            raise FileNotFoundError(f"Supply the versioned source for {case}: {source}")
        module = MODULES[case]
        work = SOURCE_ROOT / case
        design_dir = work / "results/design"
        (work / "study").mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PAPER / case / "study" / (module + ".py"), work / "study" / (module + ".py"))
        if case == "europlatano":
            stage_europlatano(source, work / "inputs/europlatano")
            run_module(work, "study.data", "pairs")
            run_module(work, "study.data", "indices")
            for window in WINDOWS[case]:
                shutil.copyfile(design_dir / f"indices_{window}.npz", design_dir / f"fold_{window}.npz")
        else:
            stage_infecar(source, work / "inputs/energigran", record["source_sha256"])
            run_module(work, "study.energy_data", "all")
        verify_cohort(design_dir, record)
        design(case)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--europlatano", type=Path, default=PAPER / "europlatano/inputs/europlatano-v1.0.0.zip")
    parser.add_argument("--infecar", type=Path, default=PAPER / "energigran/inputs/energigran/data/energigran.tsv")
    args = parser.parse_args()
    prepare({"europlatano": args.europlatano, "energigran": args.infecar})
