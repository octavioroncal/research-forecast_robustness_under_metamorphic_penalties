"""Check an extracted archive, an independently rebuilt design, or replayed results."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PAPER = ROOT.parents[1]
REFERENCE = ROOT / "resultados"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text())


def verify_archive():
    for line in (PAPER / "SHA256SUMS").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if digest(PAPER / name) != expected:
            raise ValueError(f"Archive checksum mismatch: {name}")
    print("Archive checksums verified.")


def verify_design(path, case=None):
    splits = read(REFERENCE / "verificacion.json")["particiones"]
    count = 0
    for name, metadata in splits.items():
        if case is not None and not name.startswith(case + "/"):
            continue
        destination = path / (name + ".npz")
        if not destination.exists() and name.endswith("/2026"):
            continue
        if digest(destination) != metadata["sha256"]:
            raise ValueError(f"Design differs from the frozen archive: {name}")
        count += 1
    print(f"{count} frozen designs verified.")


def verify_results(results, case=None):
    expected_cases = {"europlatano", "reserva_2026"} if case == "europlatano" else {case} if case else None
    count = 0
    for name in sorted(REFERENCE.rglob("*.json")):
        relative = name.relative_to(REFERENCE)
        if relative.name == "verificacion.json" or (case == "europlatano" and relative.name == "meteorologia.json"):
            continue
        expected = read(name)
        if expected_cases and relative.name != "meteorologia.json":
            expected = {key: value for key, value in expected.items() if key in expected_cases}
            if not expected:
                continue
        actual = read(results / relative)
        if expected != actual:
            raise ValueError(f"Replayed results differ from the frozen reference: {relative}")
        count += 1
    print(f"{count} aggregate JSON files match the frozen reference.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", action="store_true")
    parser.add_argument("--design", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--case", choices=("europlatano", "energigran"))
    args = parser.parse_args()
    if not any((args.archive, args.design, args.results)):
        parser.error("Choose at least one of --archive, --design or --results.")
    if args.archive:
        verify_archive()
    if args.design:
        verify_design(args.design, args.case)
    if args.results:
        verify_results(args.results, args.case)
