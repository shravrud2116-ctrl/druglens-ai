"""Real 3D molecule shapes for the Home hero animation.

The coordinates are built once, with RDKit (add hydrogens, ETKDG embedding,
MMFF optimisation, fixed seed 42) by `scripts/build_shapes.py` into
`assets/data/molecule_shapes.json`. The app and the browser only read that
static file, so no RDKit call happens at runtime and no CDN is needed.
Nothing is hand-drawn, and no shape is copied from a picture.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

SHAPES = Path(__file__).resolve().parents[1] / "assets" / "data" / "molecule_shapes.json"
EXAMPLES = Path(__file__).resolve().parents[1] / "assets" / "data" / "examples.json"

SEED = 42


def _bond_order(value: float) -> int:
    if value >= 3:
        return 3
    if value >= 2:
        return 2
    return 1


@lru_cache(maxsize=1)
def shapes() -> list[dict]:
    """Read the build-time shapes from static JSON."""
    try:
        data = json.loads(SHAPES.read_text(encoding="utf-8"))
        return [s for s in data.get("molecules", []) if s.get("atoms")]
    except Exception:
        return []


def build_with_rdkit() -> list[dict]:
    """Build 3D atom/bond lists from the real examples with RDKit (build step only)."""
    try:
        from rdkit import Chem
        from rdkit.Chem import AllChem
    except Exception:
        return []

    try:
        data = json.loads(EXAMPLES.read_text(encoding="utf-8"))
        examples = data.get("molecules", []) if isinstance(data, dict) else data
        examples = [item for item in examples if isinstance(item, dict) and item.get("smiles")]
    except Exception:
        return []

    out: list[dict] = []
    # The seven reference molecules, in the order the hero shows them.
    preferred = ["Aspirin", "Paracetamol", "Ibuprofen", "Caffeine",
                 "Penicillin G", "Metformin", "Atorvastatin"]
    by_name = {str(item.get("name", "")): item for item in examples}
    ordered = [by_name[name] for name in preferred if name in by_name]
    ordered += [item for item in examples if item not in ordered]

    for item in ordered:
        smiles = str(item.get("smiles", ""))
        mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            continue
        mol = Chem.AddHs(mol)
        params = AllChem.ETKDGv3()
        params.randomSeed = SEED
        if AllChem.EmbedMolecule(mol, params) != 0:
            continue
        try:
            AllChem.MMFFOptimizeMolecule(mol, maxIters=800)
        except Exception:
            pass
        conf = mol.GetConformer()
        atoms = []
        for atom in mol.GetAtoms():
            point = conf.GetAtomPosition(atom.GetIdx())
            atoms.append({
                "e": atom.GetSymbol(),
                "x": round(point.x, 3),
                "y": round(point.y, 3),
                "z": round(point.z, 3),
            })
        bonds = []
        for bond in mol.GetBonds():
            bonds.append({
                "a": bond.GetBeginAtomIdx(),
                "b": bond.GetEndAtomIdx(),
                "o": _bond_order(bond.GetBondTypeAsDouble()),
            })
        if len(atoms) < 4:
            continue
        out.append({"name": str(item.get("name", "")), "atoms": atoms, "bonds": bonds})
        if len(out) >= 7:
            break
    return out


__all__ = ["shapes", "build_with_rdkit"]
