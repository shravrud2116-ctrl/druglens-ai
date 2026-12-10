"""Load the files that train.py wrote.

The app never invents a metric. Everything on the Model Performance page comes
through these loaders, straight from assets/results/. If you have not trained
yet, the loaders report that clearly instead of showing zeros.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from utils.endpoints import ENDPOINTS

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "assets" / "data"
RESULTS_DIR = ROOT / "assets" / "results"
MODEL_DIR = ROOT / "assets" / "models"
STATIC_DIR = ROOT / "static"

METRICS_CSV = RESULTS_DIR / "metrics.csv"
METRICS_JSON = RESULTS_DIR / "metrics.json"
ROC_JSON = RESULTS_DIR / "roc_curves.json"
CONFUSION_JSON = RESULTS_DIR / "confusion_matrices.json"
IMPORTANCE_CSV = RESULTS_DIR / "feature_importance.csv"
DESCRIPTOR_JSON = RESULTS_DIR / "descriptor_importance.json"
DATASET_JSON = RESULTS_DIR / "dataset_stats.json"
COMPARISON_CSV = RESULTS_DIR / "model_comparison.csv"
SUMMARY_JSON = RESULTS_DIR / "training_summary.json"
PROBABILITIES_CSV = RESULTS_DIR / "test_probabilities.csv"
FAMILIARITY_JSON = RESULTS_DIR / "familiarity.json"
CALIBRATION_JSON = RESULTS_DIR / "calibration.json"
THRESHOLDS_JSON = RESULTS_DIR / "thresholds.json"
SPLIT_COMPARISON_JSON = RESULTS_DIR / "split_comparison.json"
SEED_SUMMARY_CSV = RESULTS_DIR / "seed_summary.csv"
EXPERIMENTS_CSV = RESULTS_DIR / "experiments_summary.csv"
NEIGHBOUR_NPZ = RESULTS_DIR / "neighbour_data.npz"
CLEAN_CSV = DATA_DIR / "tox21_clean.csv.gz"
EXAMPLES_JSON = DATA_DIR / "examples.json"


def _primary_model_name() -> str:
    """The model family the training run actually deployed and evaluated."""
    try:
        payload = json.loads(SUMMARY_JSON.read_text(encoding="utf-8"))
        return str(payload.get("primary_model") or "RandomForest")
    except Exception:
        return "RandomForest"


# The model the app uses for predictions. train.py records the chosen family.
PRIMARY_MODEL = _primary_model_name()


class NotTrainedError(RuntimeError):
    """Raised when the app is started before train.py has been run."""


def is_trained() -> bool:
    """True when a full set of Random Forest models exists on disk."""
    return METRICS_CSV.exists() and any(MODEL_DIR.glob(f"*__{PRIMARY_MODEL}.joblib"))


def _read_json(path: Path):
    if not path.exists():
        raise NotTrainedError(
            f"Missing {path.relative_to(ROOT)}. Run `python train.py` first — it "
            "creates every file this page needs."
        )
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def load_metrics() -> pd.DataFrame:
    """One row per endpoint x model x split, with all five metrics."""
    if not METRICS_CSV.exists():
        raise NotTrainedError("No metrics yet. Run `python train.py` first.")
    return pd.read_csv(METRICS_CSV)


@lru_cache(maxsize=None)
def load_roc() -> dict:
    return _read_json(ROC_JSON)


@lru_cache(maxsize=None)
def load_confusion() -> dict:
    return _read_json(CONFUSION_JSON)


@lru_cache(maxsize=None)
def load_feature_importance() -> pd.DataFrame:
    if not IMPORTANCE_CSV.exists():
        raise NotTrainedError("No feature importances yet. Run `python train.py` first.")
    return pd.read_csv(IMPORTANCE_CSV)


@lru_cache(maxsize=None)
def load_descriptor_importance() -> dict:
    return _read_json(DESCRIPTOR_JSON)


@lru_cache(maxsize=None)
def load_dataset_stats() -> dict:
    return _read_json(DATASET_JSON)


@lru_cache(maxsize=None)
def load_comparison() -> pd.DataFrame:
    if not COMPARISON_CSV.exists():
        raise NotTrainedError("No model comparison yet. Run `python train.py` first.")
    return pd.read_csv(COMPARISON_CSV)


@lru_cache(maxsize=None)
def load_training_summary() -> dict:
    return _read_json(SUMMARY_JSON)


@lru_cache(maxsize=None)
def load_examples() -> list[dict]:
    """The reference molecules, exactly as PubChem returned them."""
    payload = _read_json(EXAMPLES_JSON)
    return payload["molecules"]


@lru_cache(maxsize=None)
def load_model(endpoint: str, model_name: str = PRIMARY_MODEL):
    """Load one trained model from disk (cached by streamlit in the app)."""
    path = MODEL_DIR / f"{endpoint}__{model_name}.joblib"
    if not path.exists():
        raise NotTrainedError(
            f"No trained model for {endpoint}. Run `python train.py` to create it."
        )
    return joblib.load(path)


def available_models() -> list[str]:
    """Which model families were actually trained (depends on XGBoost being present)."""
    if not METRICS_CSV.exists():
        return []
    return sorted(load_metrics()["model"].unique().tolist())


@lru_cache(maxsize=None)
def load_probabilities() -> pd.DataFrame:
    """Per-molecule saved probabilities for every assay, split and model family."""
    if not PROBABILITIES_CSV.exists():
        raise NotTrainedError("No saved probabilities yet. Run `python train.py` first.")
    return pd.read_csv(PROBABILITIES_CSV)


@lru_cache(maxsize=None)
def load_familiarity() -> dict:
    return _read_json(FAMILIARITY_JSON)


@lru_cache(maxsize=None)
def load_calibration() -> dict:
    return _read_json(CALIBRATION_JSON)


@lru_cache(maxsize=None)
def load_thresholds() -> dict:
    return _read_json(THRESHOLDS_JSON)


@lru_cache(maxsize=None)
def load_split_comparison() -> dict:
    return _read_json(SPLIT_COMPARISON_JSON)


@lru_cache(maxsize=None)
def load_seed_summary() -> pd.DataFrame:
    if not SEED_SUMMARY_CSV.exists():
        raise NotTrainedError("No multi-seed results yet. Run `python train.py` first.")
    return pd.read_csv(SEED_SUMMARY_CSV)


@lru_cache(maxsize=None)
def load_experiments() -> pd.DataFrame:
    if not EXPERIMENTS_CSV.exists():
        raise NotTrainedError("No experiment table yet. Run the search in scripts/retrain.py.")
    return pd.read_csv(EXPERIMENTS_CSV)


@lru_cache(maxsize=None)
def load_neighbour_data() -> dict:
    """Training fingerprints + labels, packed, for the familiarity check."""
    if not NEIGHBOUR_NPZ.exists():
        raise NotTrainedError("No neighbour data yet. Run `python train.py` first.")
    payload = np.load(NEIGHBOUR_NPZ, allow_pickle=True)
    bits = np.unpackbits(payload["packed"], axis=1).astype(np.uint8)
    return {
        "bits": bits,
        "labels": payload["labels"],
        "split": payload["split"],
        "smiles": payload["smiles"],
        "radius": int(payload["radius"]),
        "bits_count": int(payload["bits"]),
    }


@lru_cache(maxsize=None)
def load_coverage() -> dict:
    """The measured coverage audit (assets/results/coverage.json), or {} if absent."""
    path = RESULTS_DIR / "coverage.json"
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def load_clean_table() -> pd.DataFrame:
    """The cleaned Tox21 table with each molecule's split."""
    if not CLEAN_CSV.exists():
        raise NotTrainedError("No cleaned Tox21 table yet. Run `python train.py` first.")
    return pd.read_csv(CLEAN_CSV)


def endpoint_bit_importance(endpoint: str) -> dict[int, float]:
    """Fingerprint bits -> Random Forest importance, for one endpoint."""
    table = load_feature_importance()
    rows = table[table["endpoint"] == endpoint]
    result: dict[int, float] = {}
    for row in rows.itertuples():
        if str(row.feature).startswith("morgan_"):
            result[int(str(row.feature).split("_")[1])] = float(row.importance)
    return result


def all_endpoints() -> list[str]:
    return list(ENDPOINTS)
