"""Prepare, train or replay the journal's primary forecasting experiment."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
STAGES = {
    "all": ("prepare", "train", "analyze", "reanalysis"),
    "prepare": ("prepare",),
    "train": ("train",),
    "analyze": ("analyze", "reanalysis"),
    "replay": ("replay", "reanalysis"),
    "reanalysis": ("reanalysis",),
}


def run(args):
    workspace = args.run_dir or ROOT / "runs"
    if args.run_dir is None and args.case != "all":
        workspace = workspace / args.case
    workspace = workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["PICOTA_REPLICATION_RUN"] = str(workspace)
    env["PICOTA_REPLICATION_SOURCE"] = str(workspace / "source")
    env.pop("PICOTA_REPLICATION_CASE", None)
    if args.case != "all":
        env["PICOTA_REPLICATION_CASE"] = args.case

    log = workspace / "execution.log"
    status = workspace / "status.json"
    stages = {
        "prepare": ["prepare.py"],
        "train": ["experiment.py", "train", "--workers", str(args.workers)],
        "analyze": ["analysis.py", "--workers", str(args.workers)],
        "replay": ["analysis.py", "--replay", "--workers", str(args.workers)],
        "reanalysis": ["reanalyze_robustness.py"],
    }
    for option in ("europlatano", "infecar"):
        if source := getattr(args, option):
            stages["prepare"] += [f"--{option}", str(source.resolve())]
    scope = workspace / "scope.json"
    scope_value = {"case": args.case}
    if scope.exists() and json.loads(scope.read_text()) != scope_value:
        raise ValueError("Use a separate --run-dir for a different case selection.")
    scope.write_text(json.dumps(scope_value) + "\n")

    for stage in STAGES[args.stage]:
        status.write_text(json.dumps({"state": "running", "stage": stage}) + "\n")
        print(f"{stage} · {log}", flush=True)
        try:
            with log.open("a") as output:
                output.write(f"\n{stage}\n")
                output.flush()
                subprocess.run([sys.executable, *stages[stage]], cwd=ROOT, env=env, stdout=output,
                               stderr=subprocess.STDOUT, check=True, timeout=7200)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            status.write_text(json.dumps({"state": "failed", "stage": stage}) + "\n")
            raise
    status.write_text(json.dumps({"state": "completed", "stage": args.stage}) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, default="all")
    parser.add_argument("--case", choices=("all", "europlatano", "energigran"), default="all")
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--europlatano", type=Path)
    parser.add_argument("--infecar", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.workers < 1:
        parser.error("--workers must be positive")
    run(args)
