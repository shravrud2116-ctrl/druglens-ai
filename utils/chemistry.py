"""All chemistry work lives here.

Every number in DrugLens AI that describes a molecule comes from RDKit (the
industry-standard open-source chemistry toolkit) through this file. Nothing is
guessed: if RDKit cannot parse a molecule, we say so instead of inventing values.

Two jobs:
  1. Turn a molecule into the numbers our machine-learning model needs
     (`mol_to_features`) and turn it into the numbers a chemist wants to read
     (`analyze`).
  2. Apply the well-known drug-likeness guidelines (Lipinski, Veber) and the
     QED score, using their published definitions.
"""

from __future__ import annotations

from typing import Any

import numpy as np
from rdkit import Chem, RDLogger, rdBase
from rdkit.Chem import (
    AllChem,
    Crippen,
    DataStructs,
    Descriptors,
    Draw,
    Lipinski,
    QED,
    rdMolDescriptors,
)
from rdkit.Chem.Draw import rdMolDraw2D
from rdkit.Chem.FilterCatalog import FilterCatalog, FilterCatalogParams
from rdkit.Chem.Scaffolds import MurckoScaffold

from utils import features

# RDKit prints a warning line for every odd-but-usable SMILES. We silence only
# those warnings so the terminal stays readable; real errors are still raised.
RDLogger.DisableLog("rdApp.warning")

# ---------------------------------------------------------------------------
# Feature definition
# ---------------------------------------------------------------------------
# The model sees four kinds of information about each molecule:
#   * a Morgan fingerprint: a 2048-bit "fingerprint" of which small atom
#     neighbourhoods (radius 2 = atom plus its neighbours and their neighbours)
#     exist in the molecule. It is the standard way to give a tree model a
#     molecule.
#   * seven whole-molecule descriptor numbers, listed below.
MORGAN_RADIUS = features.MORGAN_RADIUS
MORGAN_BITS = features.MORGAN_BITS

DESCRIPTOR_NAMES: tuple[str, ...] = features.BASE_DESCRIPTOR_NAMES

# The exact column order used by train.py AND by the app. They must match, or
# the model would receive the wrong numbers in the wrong positions. The active
# set is read from assets/results/feature_config.json (see utils/features.py).
FEATURE_NAMES: tuple[str, ...] = features.active_feature_names()

# A molecule bigger than this is refused: it would be slow to draw/embed and is
# far outside the size range of the Tox21 training data.
MAX_HEAVY_ATOMS = 120


# ---------------------------------------------------------------------------
# Reading molecules
# ---------------------------------------------------------------------------
def parse_smiles(smiles: str) -> tuple[Chem.Mol | None, str | None]:
    """Read a SMILES string and return (molecule, error_message).

    A SMILES string is text that describes a molecule, e.g. "CC(=O)Oc1ccccc1C(=O)O"
    for aspirin. RDKit either understands it or it does not; when it does not we
    return a friendly explanation instead of crashing.
    """
    text = (smiles or "").strip()
    if not text:
        return None, "Please type a SMILES string first."

    # RDKit writes its own parser warnings; we replace them with the friendly
    # message below, so keep the terminal clean.
    with rdBase.BlockLogs():
        mol = Chem.MolFromSmiles(text)
    if mol is None:
        return None, (
            "That SMILES could not be read as a molecule. Check the spelling: "
            "brackets must be closed, ring numbers must come in pairs, and only "
            "element symbols (C, N, O, S, Cl ...) are allowed."
        )

    # A valid but empty structure (e.g. "  ") would break drawing and embedding.
    if mol.GetNumAtoms() == 0:
        return None, "That SMILES describes an empty molecule. Add at least one atom."

    if mol.GetNumHeavyAtoms() > MAX_HEAVY_ATOMS:
        return None, (
            f"That molecule has {mol.GetNumHeavyAtoms()} heavy atoms, which is more "
            f"than this screening tool handles (limit {MAX_HEAVY_ATOMS}). Try a "
            "smaller fragment."
        )
    return mol, None


def canonical_smiles(mol: Chem.Mol) -> str:
    """The single standard spelling of a molecule (so duplicates are detectable)."""
    return Chem.MolToSmiles(mol, canonical=True)


def scaffold_smiles(mol: Chem.Mol) -> str:
    """The Murcko scaffold: the ring-and-linker skeleton with side chains removed.

    Used to build the scaffold split. Molecules sharing a scaffold are chemically
    related, so we keep them in the same split to avoid an optimistic score.
    """
    try:
        return MurckoScaffold.MurckoScaffoldSmiles(mol=mol, includeChirality=False)
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Molecular properties (all computed by RDKit)
# ---------------------------------------------------------------------------
def compute_properties(mol: Chem.Mol) -> dict[str, Any]:
    """Every standard property the app displays, calculated from the structure."""
    return {
        "canonical_smiles": canonical_smiles(mol),
        "formula": rdMolDescriptors.CalcMolFormula(mol),
        "molecular_weight": float(Descriptors.MolWt(mol)),
        "exact_mass": float(Descriptors.ExactMolWt(mol)),
        "logp": float(Crippen.MolLogP(mol)),
        "tpsa": float(rdMolDescriptors.CalcTPSA(mol)),
        "hbd": int(rdMolDescriptors.CalcNumHBD(mol)),
        "hba": int(rdMolDescriptors.CalcNumHBA(mol)),
        "rotatable_bonds": int(Lipinski.NumRotatableBonds(mol)),
        "rings": int(rdMolDescriptors.CalcNumRings(mol)),
        "aromatic_rings": int(rdMolDescriptors.CalcNumAromaticRings(mol)),
        "heavy_atoms": int(mol.GetNumHeavyAtoms()),
        "qed": float(QED.qed(mol)),
        "inchi_key": Chem.MolToInchiKey(mol),
        "formal_charge": int(Chem.GetFormalCharge(mol)),
    }


# ---------------------------------------------------------------------------
# Drug-likeness guidelines
# ---------------------------------------------------------------------------
# Lipinski's "Rule of 5" (Lipinski et al., 1997): a molecule that breaks at most
# one of these four limits was often orally active in their dataset.
LIPINSKI_LIMITS = {
    "molecular_weight": 500.0,
    "logp": 5.0,
    "hbd": 5,
    "hba": 10,
}


def lipinski_rules(props: dict[str, Any]) -> list[dict[str, Any]]:
    """One row per rule, ready to render as a pass/fail badge."""
    return [
        {
            "name": "Molecular weight",
            "value": f"{props['molecular_weight']:.1f} Da",
            "limit": f"≤ {LIPINSKI_LIMITS['molecular_weight']:.0f} Da",
            "passed": props["molecular_weight"] <= LIPINSKI_LIMITS["molecular_weight"],
        },
        {
            "name": "LogP (lipophilicity)",
            "value": f"{props['logp']:.2f}",
            "limit": f"≤ {LIPINSKI_LIMITS['logp']:.0f}",
            "passed": props["logp"] <= LIPINSKI_LIMITS["logp"],
        },
        {
            "name": "H-bond donors",
            "value": f"{props['hbd']}",
            "limit": f"≤ {LIPINSKI_LIMITS['hbd']}",
            "passed": props["hbd"] <= LIPINSKI_LIMITS["hbd"],
        },
        {
            "name": "H-bond acceptors",
            "value": f"{props['hba']}",
            "limit": f"≤ {LIPINSKI_LIMITS['hba']}",
            "passed": props["hba"] <= LIPINSKI_LIMITS["hba"],
        },
    ]


def lipinski_verdict(props: dict[str, Any]) -> dict[str, Any]:
    """Apply the published rule: drug-like if at most one rule is broken."""
    rules = lipinski_rules(props)
    breaks = sum(1 for rule in rules if not rule["passed"])
    return {
        "breaks": breaks,
        "passed": breaks <= 1,
        "summary": (
            f"Breaks {breaks} of 4 rules"
            + (" — inside the Rule of 5." if breaks <= 1 else " — outside the Rule of 5.")
        ),
    }


# Veber et al., 2002: oral bioavailability is likely when rotatable bonds <= 10
# and polar surface area <= 140 Å².
VEBER_LIMITS = {"rotatable_bonds": 10, "tpsa": 140.0}


def veber_rules(props: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "name": "Rotatable bonds",
            "value": f"{props['rotatable_bonds']}",
            "limit": f"≤ {VEBER_LIMITS['rotatable_bonds']}",
            "passed": props["rotatable_bonds"] <= VEBER_LIMITS["rotatable_bonds"],
        },
        {
            "name": "Polar surface area",
            "value": f"{props['tpsa']:.1f} Å²",
            "limit": f"≤ {VEBER_LIMITS['tpsa']:.0f} Å²",
            "passed": props["tpsa"] <= VEBER_LIMITS["tpsa"],
        },
    ]


def druglikeness_scores(props: dict[str, Any]) -> dict[str, float]:
    """Normalise each property to 0–1 for the radar chart.

    1.0 means "comfortably inside the guideline", 0.0 means "far outside".
    The scoring rule is the same for every axis: start at 1.0 and subtract the
    amount by which the value overshoots its limit, divided by that limit.
    QED is already a 0–1 score, so it is used as-is. These are derived from the
    measured properties — no value is stored or invented.
    """
    def overshoot_score(value: float, limit: float) -> float:
        return float(min(1.0, max(0.0, 1.0 - max(0.0, value - limit) / limit)))

    return {
        "Molecular weight": overshoot_score(props["molecular_weight"], LIPINSKI_LIMITS["molecular_weight"]),
        "LogP": overshoot_score(props["logp"], LIPINSKI_LIMITS["logp"]),
        "Polar surface area": overshoot_score(props["tpsa"], VEBER_LIMITS["tpsa"]),
        "H-bond donors": overshoot_score(props["hbd"], LIPINSKI_LIMITS["hbd"]),
        "H-bond acceptors": overshoot_score(props["hba"], LIPINSKI_LIMITS["hba"]),
        "Rotatable bonds": overshoot_score(props["rotatable_bonds"], VEBER_LIMITS["rotatable_bonds"]),
        "QED score": float(min(1.0, max(0.0, props["qed"]))),
    }


_PAINS_CATALOG: FilterCatalog | None = None


def _pains_catalog() -> FilterCatalog | None:
    """Build the PAINS filter once and reuse it (it is not free to create)."""
    global _PAINS_CATALOG
    if _PAINS_CATALOG is None:
        try:
            params = FilterCatalogParams()
            # PAINS = Pan-Assay Interference Compounds: substructures that give
            # false positives in many lab assays. Three published filter sets.
            params.AddCatalog(FilterCatalogParams.FilterCatalogs.PAINS)
            _PAINS_CATALOG = FilterCatalog(params)
        except Exception:
            _PAINS_CATALOG = None
    return _PAINS_CATALOG


def pains_alerts(mol: Chem.Mol) -> list[str]:
    """Names of PAINS substructures found in the molecule (empty list = clean)."""
    catalog = _pains_catalog()
    if catalog is None:
        return []
    matches = catalog.GetMatches(mol)
    return sorted({entry.GetDescription() for entry in matches})


# ---------------------------------------------------------------------------
# Featurisation for the model
# ---------------------------------------------------------------------------
# Elements the Tox21 training data barely contains. A Tanimoto similarity can
# look high for an inorganic salt because a few tiny fragments match, so the app
# treats metal-containing structures as outside its experience.
METAL_ATOMIC_NUMBERS = frozenset(
    set(range(21, 31)) | set(range(39, 49)) | set(range(57, 81))
    | {3, 4, 11, 12, 13, 19, 20, 31, 37, 38, 49, 50, 55, 56, 81, 82, 83, 84, 87, 88}
)


def coverage_features(mol: Chem.Mol) -> dict:
    """Structural facts used to judge whether a molecule is inside the model's world.

    These are measured from the molecule itself; no model and no label is used.
    """
    fingerprint = morgan_fingerprint(mol)
    return {
        "heavy_atoms": int(mol.GetNumHeavyAtoms()),
        "on_bits": int(fingerprint.GetNumOnBits()),
        "fragments": int(len(Chem.GetMolFrags(mol))),
        "has_metal": bool(
            any(atom.GetAtomicNum() in METAL_ATOMIC_NUMBERS for atom in mol.GetAtoms())
        ),
    }


def morgan_fingerprint(mol: Chem.Mol, bit_info: dict | None = None):
    """2048-bit Morgan fingerprint (radius 2) as an RDKit bit vector."""
    return AllChem.GetMorganFingerprintAsBitVect(
        mol, MORGAN_RADIUS, nBits=MORGAN_BITS, bitInfo=bit_info
    )


def descriptor_vector(mol: Chem.Mol) -> list[float]:
    """The seven whole-molecule numbers, in the fixed order of DESCRIPTOR_NAMES."""
    return [
        float(Descriptors.MolWt(mol)),
        float(Crippen.MolLogP(mol)),
        float(rdMolDescriptors.CalcTPSA(mol)),
        float(rdMolDescriptors.CalcNumHBD(mol)),
        float(rdMolDescriptors.CalcNumHBA(mol)),
        float(Lipinski.NumRotatableBonds(mol)),
        float(rdMolDescriptors.CalcNumRings(mol)),
    ]


def mol_to_features(mol: Chem.Mol) -> np.ndarray:
    """One molecule -> one row of numbers, the model's input.

    The row is built by utils/features.py from the feature set recorded in
    assets/results/feature_config.json, so the app can never disagree with the
    training run about which numbers go where.
    """
    return features.mol_features(mol)


def descriptor_offset() -> int:
    """Index of the first whole-molecule descriptor in the feature row."""
    return len(FEATURE_NAMES) - len([n for n in FEATURE_NAMES if not n.startswith(("morgan", "maccs"))])


def featurize_smiles(smiles: str) -> np.ndarray | None:
    """Convenience wrapper used by train.py. Returns None for invalid SMILES."""
    mol, _ = parse_smiles(smiles)
    if mol is None:
        return None
    return mol_to_features(mol)


def analyze(smiles: str) -> tuple[dict[str, Any] | None, str | None]:
    """Full analysis of a SMILES string: properties, rules, PAINS alerts."""
    mol, error = parse_smiles(smiles)
    if mol is None:
        return None, error

    props = compute_properties(mol)
    props["lipinski"] = lipinski_rules(props)
    props["lipinski_verdict"] = lipinski_verdict(props)
    props["veber"] = veber_rules(props)
    props["veber_passed"] = all(rule["passed"] for rule in props["veber"])
    props["pains"] = pains_alerts(mol)
    props["radar"] = druglikeness_scores(props)
    return props, None


# ---------------------------------------------------------------------------
# Explaining a prediction with real substructures
# ---------------------------------------------------------------------------
_ELEMENT_WORDS = {
    "C": "carbon", "N": "nitrogen", "O": "oxygen", "S": "sulfur",
    "P": "phosphorus", "F": "fluorine", "Cl": "chlorine", "Br": "bromine",
    "I": "iodine", "B": "boron", "Si": "silicon", "Se": "selenium",
    "Na": "sodium", "K": "potassium", "Mg": "magnesium", "Ca": "calcium",
    "Zn": "zinc", "Fe": "iron", "Cu": "copper", "As": "arsenic",
    "Hg": "mercury", "Pb": "lead", "Li": "lithium", "Al": "aluminium",
}


def _atom_words(atom: Chem.Atom) -> str:
    """Plain-English name for one atom, e.g. 'aromatic carbon'."""
    symbol = atom.GetSymbol()
    word = _ELEMENT_WORDS.get(symbol, symbol)
    return f"aromatic {word}" if atom.GetIsAromatic() else word


def _fragment_smiles(mol: Chem.Mol, atoms: list[int]) -> str:
    """SMILES of just these atoms, with no hydrogens added.

    A cut-out fragment has open valences, so RDKit would otherwise fill them
    with hydrogens and print e.g. CH4 for a single carbon. Suppressing implicit
    hydrogens keeps the notation honest: [C] means "one carbon atom of the real
    molecule", not "methane".
    """
    if len(atoms) == 1:
        return f"[{mol.GetAtomWithIdx(atoms[0]).GetSymbol()}]"
    try:
        rw = Chem.RWMol(mol)
        for atom in rw.GetAtoms():
            atom.SetNoImplicit(True)
        return Chem.MolFragmentToSmiles(rw, atomsToUse=sorted(atoms), canonical=True)
    except Exception:
        return ""


def fingerprint_fragments(
    mol: Chem.Mol, bit_importances: dict[int, float], top_n: int = 5
) -> list[dict[str, Any]]:
    """For the fingerprint bits present in this molecule, show the real atoms.

    The Random Forest ranks its inputs by how much they reduced error during
    training. A fingerprint bit is not a free-floating molecule, so we ask RDKit
    which atoms of THIS molecule created that bit (`bitInfo`) and return those
    atom indices. The caller highlights them on the real 2D drawing. Radius-0
    bits get a plain description such as "one aromatic carbon atom" instead of
    a formula, because a single atom is not methane, water or ammonia.

    This explains which inputs the model leans on. It is not a causal claim.
    """
    bit_info: dict[int, list[tuple[int, int]]] = {}
    morgan_fingerprint(mol, bit_info=bit_info)

    found: list[dict[str, Any]] = []
    for bit, environments in bit_info.items():
        importance = float(bit_importances.get(int(bit), 0.0))
        if importance <= 0:
            continue
        atom_idx, radius = max(environments, key=lambda env: env[1])
        atoms: list[int]
        if radius == 0:
            atoms = [atom_idx]
            label = f"one {_atom_words(mol.GetAtomWithIdx(atom_idx))} atom"
        else:
            bond_ids = list(Chem.FindAtomEnvironmentOfRadiusN(mol, radius, atom_idx))
            atom_set: set[int] = {atom_idx}
            for bond_id in bond_ids:
                bond = mol.GetBondWithIdx(bond_id)
                atom_set.add(bond.GetBeginAtomIdx())
                atom_set.add(bond.GetEndAtomIdx())
            atoms = sorted(atom_set)
            label = (
                f"one {_atom_words(mol.GetAtomWithIdx(atom_idx))} atom with the atoms "
                f"within {int(radius)} bond(s) of it ({len(atoms)} atoms)"
            )
        found.append(
            {
                "fragment": _fragment_smiles(mol, atoms),
                "label": label,
                "atoms": atoms,
                "importance": importance,
                "radius": int(radius),
            }
        )

    # Highest-weighted substructures first, without repeating the same atoms.
    found.sort(key=lambda row: row["importance"], reverse=True)
    unique: list[dict[str, Any]] = []
    seen: set[tuple[int, ...]] = set()
    for row in found:
        key = tuple(row["atoms"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(row)
        if len(unique) == top_n:
            break
    return unique


def fragment_for_bit(mol: Chem.Mol, bit: int) -> dict[str, Any] | None:
    """The atoms and honest label for one fingerprint bit in this molecule."""
    rows = fingerprint_fragments(mol, {int(bit): 1.0}, top_n=1)
    return rows[0] if rows else None


def render_highlighted_png(
    mol: Chem.Mol,
    atoms: list[int],
    width: int = 420,
    height: int = 300,
    colour: tuple[float, float, float] = (0.18, 0.77, 0.71),
) -> bytes:
    """Draw the whole molecule and highlight one fragment's real atoms.

    This is the honest alternative to drawing the fragment as a separate
    molecule: the reader sees where the atoms sit in the actual structure.
    """
    highlight_bonds = [
        bond.GetIdx()
        for bond in mol.GetBonds()
        if bond.GetBeginAtomIdx() in set(atoms) and bond.GetEndAtomIdx() in set(atoms)
    ]
    drawer = rdMolDraw2D.MolDraw2DCairo(width, height)
    options = drawer.drawOptions()
    options.bondLineWidth = 2.2
    options.padding = 0.06
    rdMolDraw2D.PrepareAndDrawMolecule(
        drawer,
        mol,
        highlightAtoms=list(atoms),
        highlightBonds=highlight_bonds,
        highlightAtomColors={index: colour for index in atoms},
        highlightBondColors={index: colour for index in highlight_bonds},
    )
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def render_2d_png(mol: Chem.Mol, width: int = 620, height: int = 440) -> bytes:
    """Draw the molecule with RDKit and return PNG bytes.

    The drawing is always on white: chemical drawings are read against white
    paper, so the card keeps that convention in both light and dark themes.
    """
    drawer = Draw.MolDraw2DCairo(width, height)
    options = drawer.drawOptions()
    options.bondLineWidth = 2.2
    options.fixedBondLength = 34
    options.addStereoAnnotation = True
    options.padding = 0.08
    drawer.DrawMolecule(mol)
    drawer.FinishDrawing()
    return drawer.GetDrawingText()


def embed_3d(smiles: str, seed: int = 42) -> tuple[str | None, str | None]:
    """Build a real 3D conformer for the 3D viewer, with hydrogens removed.

    ETKDG generates coordinates and MMFF relaxes them, so the geometry comes
    from physics rather than from a picture. The hydrogens take part in that
    calculation and are then dropped, so the viewer shows the heavy-atom
    skeleton and its element symbols without a shell of small white atoms.
    Returns (molblock, error).
    """
    mol, error = parse_smiles(smiles)
    if mol is None:
        return None, error

    mol_h = Chem.AddHs(mol)
    params = AllChem.ETKDGv3()
    params.randomSeed = seed
    if AllChem.EmbedMolecule(mol_h, params) != 0:
        params.useRandomCoords = True
        if AllChem.EmbedMolecule(mol_h, params) != 0:
            return None, (
                "I could not build a 3D shape for this molecule. It is usually a very "
                "strained or very large structure; the 2D drawing and properties still work."
            )
    try:
        AllChem.MMFFOptimizeMolecule(mol_h, maxIters=250)
    except Exception:
        pass  # a rough geometry is still viewable
    # Keep the heavy atoms and their relaxed coordinates; drop the hydrogens.
    return Chem.MolToMolBlock(Chem.RemoveHs(mol_h)), None


def descriptor_importance(
    bit_importances: dict[int, float], descriptor_importances: dict[str, float], top_n: int = 3
) -> list[dict[str, Any]]:
    """The most-used descriptor features, with their real importance values."""
    rows = [{"name": name, "importance": float(value)} for name, value in descriptor_importances.items()]
    rows.sort(key=lambda row: row["importance"], reverse=True)
    return rows[:top_n]
