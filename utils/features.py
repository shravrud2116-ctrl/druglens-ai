"""Feature builders for DrugLens AI.

The app and the training script must feed the model exactly the same numbers in
the same order. This module is the single place that defines those numbers.

Every candidate feature set starts with the same 2,048-bit Morgan fingerprint
(radius 2). That is deliberate: the 3D/2D explanation code and the
"is this molecule familiar?" similarity check both use those exact bits, so the
similarity search always compares apples with apples.

A feature set is described by a small dictionary:

    {"fingerprints": [{"type": "morgan_bits", "radius": 2, "n_bits": 2048},
                      {"type": "maccs"}],
     "descriptors": ["base"]}

`base` is the seven RDKit descriptors the original model used. `rdkit2d` is the
whole RDKit 2D descriptor block (non-finite columns are dropped during
training and the kept column indices are written to the config file).

The active set is read from assets/results/feature_config.json, which
scripts/retrain.py writes after the honest search. If that file is missing the
original set is used, so the app still starts on a fresh checkout.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import AllChem, Crippen, Descriptors, Lipinski, MACCSkeys, rdMolDescriptors

RDLogger.DisableLog("rdApp.*")

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "assets" / "results" / "feature_config.json"

MORGAN_RADIUS = 2
MORGAN_BITS = 2048

BASE_DESCRIPTOR_NAMES: tuple[str, ...] = (
    "MolWt",
    "MolLogP",
    "TPSA",
    "NumHDonors",
    "NumHAcceptors",
    "NumRotatableBonds",
    "RingCount",
)

# Names of the whole RDKit 2D descriptor block, in the fixed order RDKit uses.
RDKIT2D_NAMES: tuple[str, ...] = tuple(rdMolDescriptors.Properties().GetPropertyNames())

SPECS: dict[str, dict[str, Any]] = {
    "morgan2_2048_desc": {
        "fingerprints": [{"type": "morgan_bits", "radius": 2, "n_bits": 2048}],
        "descriptors": ["base"],
    },
    "morgan2_count2048_desc": {
        "fingerprints": [{"type": "morgan_counts", "radius": 2, "n_bits": 2048}],
        "descriptors": ["base"],
    },
    "morgan3_2048_desc": {
        "fingerprints": [{"type": "morgan_bits", "radius": 3, "n_bits": 2048}],
        "descriptors": ["base"],
    },
    "morgan2_4096_desc": {
        "fingerprints": [{"type": "morgan_bits", "radius": 2, "n_bits": 4096}],
        "descriptors": ["base"],
    },
    "maccs_desc": {
        "fingerprints": [{"type": "maccs"}],
        "descriptors": ["base"],
    },
    "morgan2_maccs_desc": {
        "fingerprints": [{"type": "morgan_bits", "radius": 2, "n_bits": 2048}, {"type": "maccs"}],
        "descriptors": ["base"],
    },
    "morgan2_2048_desc_rdkit2d": {
        "fingerprints": [{"type": "morgan_bits", "radius": 2, "n_bits": 2048}],
        "descriptors": ["base", "rdkit2d"],
    },
}

DEFAULT_SPEC_NAME = "morgan2_2048_desc"


# ---------------------------------------------------------------------------
# Small block builders
# ---------------------------------------------------------------------------
def base_descriptors(mol: Chem.Mol) -> list[float]:
    return [
        float(Descriptors.MolWt(mol)),
        float(Crippen.MolLogP(mol)),
        float(rdMolDescriptors.CalcTPSA(mol)),
        float(rdMolDescriptors.CalcNumHBD(mol)),
        float(rdMolDescriptors.CalcNumHBA(mol)),
        float(Lipinski.NumRotatableBonds(mol)),
        float(rdMolDescriptors.CalcNumRings(mol)),
    ]


@lru_cache(maxsize=1)
def _rdkit2d_props():
    return rdMolDescriptors.Properties()


def rdkit2d_descriptors(mol: Chem.Mol, keep: list[int] | None = None) -> np.ndarray:
    values = np.asarray(_rdkit2d_props().ComputeProperties(mol), dtype=np.float64)
    if keep is not None:
        values = values[np.asarray(keep, dtype=int)]
    return values


def morgan_bits(mol: Chem.Mol, radius: int = MORGAN_RADIUS, n_bits: int = MORGAN_BITS) -> np.ndarray:
    bits = np.zeros(n_bits, dtype=np.float32)
    DataStructs.ConvertToNumpyArray(AllChem.GetMorganFingerprintAsBitVect(mol, radius, nBits=n_bits), bits)
    return bits


def morgan_counts(mol: Chem.Mol, radius: int = MORGAN_RADIUS, n_bits: int = MORGAN_BITS) -> np.ndarray:
    counts = np.zeros(n_bits, dtype=np.float32)
    fp = AllChem.GetHashedMorganFingerprint(mol, radius, nBits=n_bits)
    DataStructs.ConvertToNumpyArray(fp, counts)
    # Values are small integers; cap at 255 so the matrix stays compact.
    return np.clip(counts, 0, 255)


def maccs(mol: Chem.Mol) -> np.ndarray:
    bits = np.zeros(167, dtype=np.float32)
    DataStructs.ConvertToNumpyArray(MACCSkeys.GenMACCSKeys(mol), bits)
    return bits


def _fingerprint_block(mol: Chem.Mol, spec: dict) -> np.ndarray:
    kind = spec.get("type")
    if kind == "morgan_bits":
        return morgan_bits(mol, int(spec.get("radius", 2)), int(spec.get("n_bits", 2048)))
    if kind == "morgan_counts":
        return morgan_counts(mol, int(spec.get("radius", 2)), int(spec.get("n_bits", 2048)))
    if kind == "maccs":
        return maccs(mol)
    raise ValueError(f"Unknown fingerprint type: {kind}")


# ---------------------------------------------------------------------------
# Feature set names and vectors
# ---------------------------------------------------------------------------
def fingerprint_names(spec: dict, keep2d: list[int] | None = None) -> list[str]:
    names: list[str] = []
    for fp in spec["fingerprints"]:
        kind = fp.get("type")
        if kind == "morgan_bits":
            if int(fp.get("radius", 2)) == 2 and int(fp.get("n_bits", 2048)) == 2048:
                # The primary fingerprint keeps the short name used elsewhere.
                names += [f"morgan_{i}" for i in range(2048)]
            else:
                names += [f"morgan{int(fp['radius'])}x{int(fp['n_bits'])}_{i}" for i in range(int(fp["n_bits"]))]
        elif kind == "morgan_counts":
            names += [f"morgancount_{i}" for i in range(int(fp.get("n_bits", 2048)))]
        elif kind == "maccs":
            names += [f"maccs_{i}" for i in range(167)]
    for descriptor_set in spec.get("descriptors", []):
        if descriptor_set == "base":
            names += [f"desc_{name}" for name in BASE_DESCRIPTOR_NAMES]
        elif descriptor_set == "rdkit2d":
            indices = keep2d if keep2d is not None else range(len(RDKIT2D_NAMES))
            names += [f"rd2d_{RDKIT2D_NAMES[i]}" for i in indices]
    return names


def vector_for(mol: Chem.Mol, spec: dict, keep2d: list[int] | None = None) -> np.ndarray:
    blocks: list[np.ndarray] = [_fingerprint_block(mol, fp) for fp in spec["fingerprints"]]
    for descriptor_set in spec.get("descriptors", []):
        if descriptor_set == "base":
            blocks.append(np.asarray(base_descriptors(mol), dtype=np.float32))
        elif descriptor_set == "rdkit2d":
            blocks.append(rdkit2d_descriptors(mol, keep2d).astype(np.float32))
    return np.concatenate(blocks).astype(np.float32)


def matrix_for(mols: list[Chem.Mol], spec: dict, keep2d: list[int] | None = None) -> np.ndarray:
    return np.vstack([vector_for(mol, spec, keep2d) for mol in mols]).astype(np.float32)


# ---------------------------------------------------------------------------
# The active set used by the app
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def active_config() -> dict:
    """The feature set and settings the deployed models were trained with."""
    if CONFIG_PATH.exists():
        try:
            return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"feature_set": DEFAULT_SPEC_NAME, "spec": SPECS[DEFAULT_SPEC_NAME], "rdkit2d_keep": None}


@lru_cache(maxsize=1)
def active_spec_name() -> str:
    return str(active_config().get("feature_set", DEFAULT_SPEC_NAME))


@lru_cache(maxsize=1)
def active_spec() -> dict:
    config = active_config()
    spec = config.get("spec")
    if spec:
        return spec
    return SPECS.get(config.get("feature_set", DEFAULT_SPEC_NAME), SPECS[DEFAULT_SPEC_NAME])


@lru_cache(maxsize=1)
def active_rdkit2d_keep() -> tuple[int, ...] | None:
    keep = active_config().get("rdkit2d_keep")
    return None if keep is None else tuple(int(i) for i in keep)


@lru_cache(maxsize=1)
def active_feature_names() -> tuple[str, ...]:
    keep = active_rdkit2d_keep()
    return tuple(fingerprint_names(active_spec(), None if keep is None else list(keep)))


def mol_features(mol: Chem.Mol) -> np.ndarray:
    keep = active_rdkit2d_keep()
    return vector_for(mol, active_spec(), None if keep is None else list(keep))


def active_descriptor_names() -> tuple[str, ...]:
    """Names of the whole-molecule descriptor block (not fingerprint bits)."""
    return tuple(name for name in active_feature_names() if not name.startswith(("morgan_", "maccs_", "morgancount_")) and not name.startswith("morgan"))
