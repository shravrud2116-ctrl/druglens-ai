"""Build a self-contained zip of the app for demo day.

The zip holds everything the app needs with no internet: the code, the 12
compressed Random Forest models, the saved metrics, the local fonts, 3Dmol.js,
the PWA files and the pinned requirements. It leaves out the virtual
environment, the uncompressed model originals, logs, screenshots and any
secret file.

Build:  python scripts/make_offline_backup.py
        python scripts/make_offline_backup.py --project   (full project copy)
Then:   unzip it, run run_offline.bat (Windows) or the two RUN commands in
        OFFLINE_README.txt (macOS / Linux).

The --project copy holds the whole working folder (code, data, logs, docs,
screenshots) with a date-time name. It never holds the private key in
.ssh-deploy, the virtual environment, backups or earlier dist files.
"""

from __future__ import annotations

import sys
import zipfile
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"

INCLUDE_FILES = [
    "app.py",
    "requirements.txt",
    "run_offline.bat",
    ".streamlit/config.toml",
    "README.md",
    "OFFLINE_README.txt",
]
INCLUDE_DIRS = ["utils", "static", "assets/models", "assets/results", "assets/data"]

SKIP_SUFFIXES = {".pyc", ".joblib.tmp"}
SKIP_NAMES = {"tox21.csv.gz"}


def add_file(archive: zipfile.ZipFile, path: Path, arcname: str) -> int:
    if path.suffix in SKIP_SUFFIXES or path.name in SKIP_NAMES:
        return 0
    if any(part in {"__pycache__", "models_full"} for part in path.parts):
        return 0
    archive.write(path, arcname)
    return path.stat().st_size


PROJECT_SKIP_DIRS = {".venv", "dist", "backups", ".git", "__pycache__", "venv", "node_modules"}
PROJECT_SKIP_FILES = {".ssh-deploy/id_ed25519", ".streamlit/secrets.toml"}


def build_project() -> int:
    """Write the whole project to dist/ with a date-time name, minus secrets."""
    DIST.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
    target = DIST / f"DrugLens_AI_project_{stamp}.zip"
    files = 0
    total = 0
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            parts = path.relative_to(ROOT).parts
            if any(part in PROJECT_SKIP_DIRS for part in parts):
                continue
            arcname = path.relative_to(ROOT).as_posix()
            if arcname in PROJECT_SKIP_FILES or path.suffix == ".pyc":
                continue
            archive.write(path, arcname)
            total += path.stat().st_size
            files += 1
    print(target.relative_to(ROOT))
    print(f"{files} files, {total / 1e6:.1f} MB uncompressed, {target.stat().st_size / 1e6:.1f} MB zipped")
    return 0


def main() -> int:
    script = ROOT / "OFFLINE_README.txt"
    if not script.exists():
        script.write_text(
            "DrugLens AI - offline demo copy\n\n"
            "1. Install Python 3.12 or newer.\n"
            "2. Open a terminal in this folder.\n"
            "3. python -m venv .venv\n"
            "4. .venv/Scripts/python -m pip install -r requirements.txt   (Windows)\n"
            "   .venv/bin/python -m pip install -r requirements.txt       (macOS / Linux)\n"
            "5. .venv/Scripts/python -m streamlit run app.py\n"
            "6. Open http://127.0.0.1:8501 in a browser.\n\n"
            "No internet is needed after step 4. No account is needed. Saved work\n"
            "stays in the browser tab. Molecule name search needs internet (PubChem);\n"
            "paste a SMILES string instead if the network is down.\n",
            encoding="utf-8",
        )

    if "--project" in sys.argv:
        return build_project()

    DIST.mkdir(exist_ok=True)
    target = DIST / f"druglens_offline_backup_{date.today().isoformat()}.zip"
    files = 0
    total = 0

    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name in INCLUDE_FILES:
            path = ROOT / name
            if path.exists():
                total += add_file(archive, path, name)
                files += 1
        for folder in INCLUDE_DIRS:
            for path in sorted((ROOT / folder).rglob("*")):
                if path.is_file():
                    arcname = path.relative_to(ROOT).as_posix()
                    size = add_file(archive, path, arcname)
                    if size:
                        total += size
                        files += 1

    print(f"{target.relative_to(ROOT)}")
    print(f"{files} files, {total / 1e6:.1f} MB uncompressed, {target.stat().st_size / 1e6:.1f} MB zipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
