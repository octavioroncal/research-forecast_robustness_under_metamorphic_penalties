"""Build the portable principal experiment and separate LaTeX submission archives."""
import hashlib
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
JOURNAL = ROOT.parent
PAPER = JOURNAL.parent
BUILD = ROOT / "build"
CODE = (
    "README.md", "requirements.txt", "pipeline.py", "prepare.py", "data.py", "experiment.py",
    "analysis.py", "reanalyze_robustness.py", "report.py", "checks.py", "protocol-migration.json", "generate_tables.py",
    "verify_release.py", "build_replication_packages.py", "design-manifest.json",
    "procedencia-unidades.md", ".gitignore",
)


def archive(destination, files, base):
    contents = {path.relative_to(base).as_posix(): path.read_bytes() for path in files}
    sums = "".join(f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in sorted(contents.items()))
    contents["SHA256SUMS"] = sums.encode()
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp")
    with ZipFile(temporary, "w") as bundle:
        for name, content in sorted(contents.items()):
            bundle.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
    temporary.replace(destination)
    print(destination)


def manuscript_files():
    pending = [JOURNAL / "manuscript.tex"]
    files = set()
    while pending:
        path = pending.pop()
        if path in files:
            continue
        files.add(path)
        text = path.read_text()
        pending.extend(JOURNAL / (name + ".tex") for name in re.findall(r"\\input\{([^}]+)\}", text))
        files.update(JOURNAL / name for name in re.findall(r"\\includegraphics(?:\[[^]]*\])?\{([^}]+)\}", text))
    return files


def main():
    subprocess.run([sys.executable, str(ROOT / "generate_tables.py"), "--check"], check=True)
    latex = manuscript_files()
    tables = {path for path in latex if path.name.startswith("experiment-")}
    vendor = PAPER / "europlatano/vendor"
    energy = PAPER / "energigran/inputs/energigran"
    energy_manifest = energy / "checksums.sha256"
    e_members = [line.split(maxsplit=1)[1] for line in energy_manifest.read_text().splitlines()]
    files = tables | {
        *(ROOT / name for name in CODE),
        *(path for path in (ROOT / "resultados").rglob("*") if path.suffix in (".json", ".md")),
        PAPER / "CITATION.cff",
        PAPER / "europlatano/study/data.py", PAPER / "energigran/study/energy_data.py",
        vendor / "LICENSE.md", vendor / "manifest.json", *vendor.rglob("*.py"),
        energy_manifest, *(energy / name for name in e_members if name != "data/energigran.tsv"),
    }
    archive(BUILD / "picota-v3-replication.zip", files, PAPER)
    archive(BUILD / "picota-journal-latex.zip", latex, JOURNAL)


if __name__ == "__main__":
    main()
