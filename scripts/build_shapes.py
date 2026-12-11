"""Build the Home hero molecule shapes once, with RDKit, into a static JSON.

The browser and the app never call RDKit for this file. Re-run only when the
example molecules or the drawing style change:

    python scripts/build_shapes.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils import molecule_shapes  # noqa: E402


def main() -> None:
    shapes = molecule_shapes.build_with_rdkit()
    out = ROOT / "assets" / "data" / "molecule_shapes.json"
    out.write_text(json.dumps({"molecules": shapes}, separators=(",", ":")), encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)}: {len(shapes)} molecules, {out.stat().st_size:,} bytes")
    print(", ".join(f"{s['name']} ({len(s['atoms'])})" for s in shapes))


if __name__ == "__main__":
    main()
