"""Turn a molecule into toxicity predictions using the trained models.

How it works, in one paragraph: a molecule becomes a row of numbers (the same
2,048 fingerprint bits plus MACCS keys and descriptors used in training). Each
of the 12 Random Forests looks at that row and returns the fraction of its trees
that vote "active in this assay", and that fraction is passed through the saved
Platt calibration when the training run adopted it. The calibrated result is the
probability we show.
"""

from __future__ import annotations

import math
from functools import lru_cache
from typing import Any

import numpy as np

from utils import store
from utils.chemistry import (
    coverage_features,
    DESCRIPTOR_NAMES,
    MORGAN_BITS,
    fingerprint_fragments,
    mol_to_features,
    morgan_fingerprint,
    parse_smiles,
)
from utils.endpoints import ENDPOINT_INFO, ENDPOINTS

# Risk bands. These are presentation thresholds, not data: they only decide
# which label (and colour) a probability gets. 0.5 is the model's own decision
# cut-off, so "medium" means "the model is unsure".
RISK_LOW_MAX = 0.30
RISK_HIGH_MIN = 0.70

RISK_LABELS = {
    "low": {"label": "Low", "icon": "✓", "meaning": "below 30% probability"},
    "medium": {"label": "Medium", "icon": "!", "meaning": "30–70% probability"},
    "high": {"label": "High", "icon": "▲", "meaning": "70% or higher"},
}


def risk_band(probability: float) -> str:
    if probability < RISK_LOW_MAX:
        return "low"
    if probability < RISK_HIGH_MIN:
        return "medium"
    return "high"


def confidence_note(probability: float) -> str:
    """Plain-English note about how far the probability is from the 0.5 cut-off."""
    distance = abs(probability - 0.5)
    if distance >= 0.35:
        return "The model is confident on this endpoint (far from the 0.5 cut-off)."
    if distance >= 0.15:
        return "The model leans one way but is not certain."
    return "This endpoint is close to the 0.5 cut-off, so treat it as uncertain."


def _calibrate(endpoint: str, probability: float) -> float:
    """Apply the saved Platt scaling only when the training run adopted it."""
    try:
        payload = store.load_calibration()
    except Exception:
        return probability
    if not payload.get("adopted"):
        return probability
    params = (payload.get("platt") or {}).get(endpoint)
    if not params:
        return probability
    clipped = min(max(probability, 1e-6), 1 - 1e-6)
    logit = math.log(clipped / (1 - clipped))
    return float(1 / (1 + math.exp(-(params["slope"] * logit + params["intercept"]))))


def predict_endpoint(mol, endpoint: str, model_name: str = store.PRIMARY_MODEL) -> float:
    """Probability that this molecule is active in one assay."""
    model = store.load_model(endpoint, model_name)
    features = mol_to_features(mol).reshape(1, -1)
    return _calibrate(endpoint, float(model.predict_proba(features)[0, 1]))


def predict_all(smiles: str, model_name: str = store.PRIMARY_MODEL) -> dict[str, Any]:
    """Predict every endpoint for one SMILES string.

    Returns the probabilities plus display info. Raises ValueError with a
    friendly message when the SMILES cannot be read.
    """
    mol, error = parse_smiles(smiles)
    if mol is None:
        raise ValueError(error)

    features = mol_to_features(mol).reshape(1, -1)
    probabilities: dict[str, float] = {}
    for endpoint in ENDPOINTS:
        model = store.load_model(endpoint, model_name)
        probabilities[endpoint] = _calibrate(endpoint, float(model.predict_proba(features)[0, 1]))

    return {
        "probabilities": probabilities,
        "bands": {endpoint: risk_band(value) for endpoint, value in probabilities.items()},
        "highest": max(probabilities, key=probabilities.get),
        "mean": float(np.mean(list(probabilities.values()))),
    }


def structural_drivers(smiles: str, endpoint: str, top_n: int = 5) -> dict[str, Any]:
    """Which fingerprints the Random Forest weighs most for this molecule.

    We combine the model's global feature importances with the bits that are
    actually present in this molecule, then let RDKit draw each substructure.
    """
    mol, error = parse_smiles(smiles)
    if mol is None:
        raise ValueError(error)

    bit_importance = store.endpoint_bit_importance(endpoint)
    fragments = fingerprint_fragments(mol, bit_importance, top_n=top_n)

    descriptors = store.load_descriptor_importance().get(endpoint, {})
    descriptor_rows = sorted(
        ({"name": name, "importance": float(value)} for name, value in descriptors.items()),
        key=lambda row: row["importance"],
        reverse=True,
    )[:3]

    # Express each weight relative to the strongest one shown, so the numbers
    # read as "how much this contributes compared with the top feature".
    top_weight = max([row["importance"] for row in fragments] + [0.0])
    for row in fragments:
        row["relative"] = (row["importance"] / top_weight) if top_weight > 0 else 0.0

    return {
        "fragments": fragments,
        "descriptors": descriptor_rows,
        "descriptor_names": list(DESCRIPTOR_NAMES),
        "bit_space": MORGAN_BITS,
    }


# ---------------------------------------------------------------------------
# Is this molecule familiar to the model?
# ---------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _clean_lookup() -> dict[str, dict]:
    """Canonical SMILES -> split and measured Tox21 labels (exact match only)."""
    table = store.load_clean_table()
    lookup: dict[str, dict] = {}
    for record in table.to_dict("records"):
        labels = {}
        for endpoint in ENDPOINTS:
            value = record.get(endpoint)
            labels[endpoint] = None if value is None or (isinstance(value, float) and math.isnan(value)) else int(value)
        lookup[str(record["smiles"])] = {"split": str(record["split"]), "labels": labels}
    return lookup


def tox21_record(smiles: str) -> dict | None:
    """The measured Tox21 record for this exact molecule, or None.

    An exact match means the model has seen this structure during training (if
    the row is in the train split), so its prediction is not a true test result.
    """
    mol, error = parse_smiles(smiles)
    if mol is None:
        return None
    from utils.chemistry import canonical_smiles

    return _clean_lookup().get(canonical_smiles(mol))


@lru_cache(maxsize=32)
def familiarity_all(smiles: str) -> dict[str, Any]:
    """Nearest training neighbour for each assay, with the real similarity.

    Similarity is Tanimoto on the model's own Morgan fingerprint (radius 2,
    2048 bits). The neighbour is the most similar molecule that has a label for
    that assay and belongs to the training split.
    """
    mol, error = parse_smiles(smiles)
    if mol is None:
        raise ValueError(error)

    data = store.load_neighbour_data()
    query = np.zeros(MORGAN_BITS, dtype=np.uint8)
    fp = morgan_fingerprint(mol)
    query[:] = np.frombuffer(fp.ToBitString().encode("ascii"), dtype=np.uint8) - ord("0")

    bits = data["bits"]
    query_sum = int(query.sum())
    intersections = bits @ query
    train_sums = bits.sum(axis=1)
    unions = query_sum + train_sums - intersections
    similarity = np.divide(intersections, unions, out=np.zeros(len(unions), dtype=np.float64), where=unions > 0)

    cutoffs = {}
    try:
        cutoffs = store.load_familiarity().get("cutoffs", {})
    except Exception:
        cutoffs = {}
    familiar_min = float(cutoffs.get("familiar_min", 0.5))
    somewhat_min = float(cutoffs.get("somewhat_min", 0.3))

    is_train = data["split"] == "train"
    labels = data["labels"]
    names = list(data["smiles"])

    result: dict[str, Any] = {"cutoffs": {"familiar_min": familiar_min, "somewhat_min": somewhat_min},
                              "fingerprint": {"radius": int(data["radius"]), "bits": int(data["bits_count"])},
                              "per_assay": {}}
    for column, endpoint in enumerate(ENDPOINTS):
        valid = is_train & ~np.isnan(labels[:, column])
        if not valid.any():
            continue
        masked = np.where(valid, similarity, -1.0)
        index = int(np.argmax(masked))
        value = float(masked[index])
        band = "familiar" if value >= familiar_min else ("somewhat" if value >= somewhat_min else "unfamiliar")
        result["per_assay"][endpoint] = {
            "similarity": value,
            "band": band,
            "neighbour_smiles": names[index],
            "neighbour_label": int(labels[index, column]),
        }
    return result


# ---------------------------------------------------------------------------
# SHAP explanation for the deployed tree model
# ---------------------------------------------------------------------------
_SHAP_EXPLAINERS: dict[str, Any] = {}


def shap_available() -> bool:
    try:
        import shap  # noqa: F401

        return True
    except Exception:
        return False


def shap_explanation(smiles: str, endpoint: str, top_n: int = 5) -> dict[str, Any] | None:
    """Exact TreeSHAP values for this molecule and this assay.

    Returns None when the deployed model is not a tree ensemble or shap is not
    installed. Nothing is approximated or invented.
    """
    try:
        import shap
    except Exception:
        return None

    mol, error = parse_smiles(smiles)
    if mol is None:
        raise ValueError(error)
    model = store.load_model(endpoint)
    if not hasattr(model, "estimators_"):
        return None

    explainer = _SHAP_EXPLAINERS.get(endpoint)
    if explainer is None:
        explainer = shap.TreeExplainer(model)
        _SHAP_EXPLAINERS[endpoint] = explainer

    features = mol_to_features(mol).reshape(1, -1)
    values = explainer.shap_values(features, check_additivity=False)
    array = np.asarray(values, dtype=np.float64)
    if array.ndim == 3:
        array = array[0, :, 1]
    elif array.ndim == 2:
        array = array[0]
    elif array.ndim == 1:
        array = array.reshape(-1)

    base = explainer.expected_value
    base_value = float(np.ravel(base)[-1]) if np.ndim(base) else float(base)

    from utils.chemistry import FEATURE_NAMES

    names = list(FEATURE_NAMES)
    order = np.argsort(array)[::-1]
    contributions = []
    for index in order:
        if len(contributions) >= top_n:
            break
        name = str(names[index])
        if not name.startswith("morgan"):
            continue
        bit_index = int(name.split("_")[1]) if name.startswith("morgan_") else None
        if bit_index is None:
            continue
        contributions.append({"bit": bit_index, "shap": float(array[index])})

    return {
        "base_value": base_value,
        "probability": float(model.predict_proba(features)[0, 1]),
        "top": contributions,
        "sum_top": float(sum(item["shap"] for item in contributions)),
    }


def experience_band(smiles: str) -> dict[str, Any]:
    """How far this molecule is from everything the model learned.

    The similarity band comes from the HIGHEST nearest-neighbour similarity
    across the 12 assays, which is the most generous reading of the model's
    experience. The cut-offs are the validation-chosen ones saved by train.py.

    Three structural guards can override a high similarity, because Tanimoto on
    a sparse fingerprint flatters inorganic and tiny structures:
      * a metal atom (Tox21 is almost entirely organic),
      * more than one fragment (a salt or a mixture),
      * fewer heavy atoms or fewer fingerprint bits than the training data has
        at its 1st percentile (measured by scripts/coverage_audit.py).
    When a guard fires, the molecule is reported as outside the model's
    experience, with the reason.
    """
    mol, error = parse_smiles(smiles)
    if mol is None:
        raise ValueError(error)

    coverage = store.load_coverage()
    guard = coverage.get("guard") or {}
    min_heavy = int(guard.get("min_heavy_atoms", 5))
    min_bits = int(guard.get("min_on_bits", 10))
    facts = coverage_features(mol)
    reasons: list[str] = []
    if facts["has_metal"]:
        reasons.append("it contains a metal atom")
    if facts["fragments"] > 1:
        reasons.append("it is more than one molecule (a salt or a mixture)")
    if facts["heavy_atoms"] < min_heavy:
        reasons.append(f"it has only {facts['heavy_atoms']} heavy atoms")
    if facts["on_bits"] < min_bits:
        reasons.append("it is too small to fill even a few fingerprint bits")

    data = familiarity_all(smiles)
    rows = data.get("per_assay") or {}
    if not rows:
        return {"band": "unfamiliar", "similarity": 0.0, "assay": "",
                "reasons": reasons or ["no training neighbour found"], "facts": facts}
    assay = max(rows, key=lambda name: rows[name]["similarity"])
    row = rows[assay]
    band = "unfamiliar" if reasons else row["band"]
    return {"band": band, "similarity": float(row["similarity"]), "assay": assay,
            "reasons": reasons, "facts": facts, "cutoffs": data.get("cutoffs", {})}


def endpoint_summary(endpoint: str) -> dict[str, str]:
    return ENDPOINT_INFO.get(endpoint, {"title": endpoint, "meaning": ""})


def reliability_for(endpoint: str, split: str = "test") -> dict[str, Any] | None:
    """The measured test-score line shown under a prediction, from train.py's file."""
    metrics = store.load_metrics()
    row = metrics[
        (metrics["endpoint"] == endpoint)
        & (metrics["model"] == store.PRIMARY_MODEL)
        & (metrics["split"] == split)
    ]
    if row.empty:
        return None
    record = row.iloc[0]
    return {
        "roc_auc": None if np.isnan(record["roc_auc"]) else float(record["roc_auc"]),
        "n_positive": int(record["n_positive"]),
    }
