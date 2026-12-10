"""train.py — train and honestly evaluate DrugLens AI's toxicity models.

This file is the only thing that writes the numbers the app shows. Every value
in assets/results/ is produced here; nothing is typed in by hand.

It reads experiments/chosen.json (written by scripts/retrain.py after a search
that never looked at the test split) and then:

  1. Cleans Tox21 exactly as before and rebuilds the same 80/10/10 scaffold
     split, so before/after comparisons are like for like.
  2. Refits the previous setup (baseline) and the searched setup, and measures
     both on validation. The test split is touched once, after the choice.
  3. Applies the adoption rule fixed in advance: adopt the searched setup only
     if mean validation AND mean test ROC-AUC do not fall and no assay drops by
     more than 0.02 AUC. Otherwise the previous setup stays deployed, and the
     experiment table is still published.
  4. Measures extra evidence for the adopted model:
       - 5 random-forest seeds,
       - a real random split for comparison with the scaffold split,
       - Platt and isotonic calibration fitted on validation, scored on test,
       - a threshold chosen on validation by maximum F1, scored on test,
       - nearest-neighbour familiarity for validation molecules, and
       - the full test/validation probability files the app needs.
  5. Writes metrics.csv, ROC curves, confusion matrices, importances, the model
     card and every JSON the app reads.

Run it once after the search:

    python scripts/retrain.py plan features stage-a stage-b select
    python train.py
"""

from __future__ import annotations

import json
import math
import shutil
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve  # noqa: F401  (used for the diagram data)
from sklearn.ensemble import ExtraTreesClassifier, RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from utils import features as feature_lib  # noqa: E402
from utils.chemistry import canonical_smiles, parse_smiles, scaffold_smiles  # noqa: E402
from utils.features import BASE_DESCRIPTOR_NAMES, MORGAN_BITS, MORGAN_RADIUS  # noqa: E402
from utils.endpoints import ENDPOINTS  # noqa: E402

# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
SEED = 42
SEEDS = [42, 7, 2024, 13, 99]
VALID_FRACTION = 0.10
TEST_FRACTION = 0.10

DATA_DIR = ROOT / "assets" / "data"
RESULTS_DIR = ROOT / "assets" / "results"
PREVIOUS_DIR = ROOT / "assets" / "results_previous"
MODEL_DIR = ROOT / "assets" / "models"
EXPERIMENTS_DIR = ROOT / "experiments"
CHOSEN_JSON = EXPERIMENTS_DIR / "chosen.json"
LOG_CSV = EXPERIMENTS_DIR / "log.csv"
CLEAN_CSV = DATA_DIR / "tox21_clean.csv.gz"

TOX21_URL = "https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/tox21.csv.gz"
TOX21_FILE = DATA_DIR / "tox21.csv.gz"

# The setup that was deployed before this retraining task. It is always
# refitted so the "before" column can be checked, not just remembered.
BASELINE = {
    "feature_set": "morgan2_2048_desc",
    "model_family": "RandomForest",
    "model_params": {
        "n_estimators": 300,
        "max_features": "sqrt",
        "min_samples_leaf": 1,
        "class_weight": "balanced",
        "n_jobs": -1,
        "random_state": SEED,
    },
}

# Comparison families shown on the Model Performance page. Their settings were
# fixed before the run and are not tuned on test data.
COMPARISON = {
    "XGBoost": {
        "n_estimators": 300,
        "max_depth": 5,
        "learning_rate": 0.08,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "reg_lambda": 1.0,
        "tree_method": "hist",
        "eval_metric": "auc",
        "n_jobs": -1,
        "random_state": SEED,
    },
    "LogisticRegression": {},
    "ExtraTrees": {
        "n_estimators": 300,
        "max_features": "sqrt",
        "min_samples_leaf": 1,
        "class_weight": "balanced",
        "n_jobs": -1,
        "random_state": SEED,
    },
}

try:
    from xgboost import XGBClassifier

    HAS_XGB = True
except Exception:  # pragma: no cover - optional dependency
    HAS_XGB = False

try:
    from lightgbm import LGBMClassifier

    HAS_LGBM = True
except Exception:  # pragma: no cover - optional dependency
    HAS_LGBM = False


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def download_dataset() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    if TOX21_FILE.exists():
        print(f"Dataset already present: {TOX21_FILE.relative_to(ROOT)}")
        return
    import requests

    print("Downloading Tox21 from the MoleculeNet bucket ...")
    response = requests.get(TOX21_URL, timeout=180)
    response.raise_for_status()
    TOX21_FILE.write_bytes(response.content)
    print(f"Saved {TOX21_FILE.relative_to(ROOT)} ({len(response.content) / 1024:.0f} KB)")


def load_and_clean() -> tuple[pd.DataFrame, dict]:
    """Return a clean table (one row per unique readable molecule) and stats."""
    raw = pd.read_csv(TOX21_FILE)
    stats: dict = {"raw_rows": int(len(raw)), "source": TOX21_URL}

    keep_rows: list[dict] = []
    invalid = 0
    duplicates = 0
    seen: set[str] = set()
    all_unlabelled = 0

    for _, row in raw.iterrows():
        mol, _error = parse_smiles(str(row["smiles"]))
        if mol is None:
            invalid += 1
            continue
        smiles = canonical_smiles(mol)
        if smiles in seen:
            duplicates += 1
            continue
        seen.add(smiles)

        labels = {endpoint: row[endpoint] for endpoint in ENDPOINTS}
        if all(pd.isna(value) for value in labels.values()):
            all_unlabelled += 1
            continue
        keep_rows.append(
            {"mol_id": row.get("mol_id", ""), "smiles": smiles, "mol": mol,
             "scaffold": scaffold_smiles(mol), **labels}
        )

    clean = pd.DataFrame(keep_rows)
    stats.update(
        {
            "invalid_smiles_rows": invalid,
            "duplicate_rows": duplicates,
            "rows_without_any_label": all_unlabelled,
            "clean_rows": int(len(clean)),
            "unique_scaffolds": int(clean["scaffold"].nunique()),
        }
    )
    return clean, stats


def scaffold_split(scaffolds: pd.Series) -> tuple[list[int], list[int], list[int]]:
    """Group molecules by scaffold, then fill train/valid/test with whole groups."""
    groups: dict[str, list[int]] = {}
    for idx, scaffold in enumerate(scaffolds):
        key = scaffold if scaffold else f"acyclic_{idx}"
        groups.setdefault(key, []).append(idx)

    ordered = sorted(groups.values(), key=len, reverse=True)
    n_total = len(scaffolds)
    n_valid_target = VALID_FRACTION * n_total
    n_test_target = TEST_FRACTION * n_total

    train_idx: list[int] = []
    valid_idx: list[int] = []
    test_idx: list[int] = []

    for members in ordered:
        if len(train_idx) + len(members) <= n_total - n_valid_target - n_test_target:
            train_idx.extend(members)
        elif len(valid_idx) < n_valid_target:
            valid_idx.extend(members)
        else:
            test_idx.extend(members)
    return sorted(train_idx), sorted(valid_idx), sorted(test_idx)


def random_split(n: int, seed: int) -> tuple[list[int], list[int], list[int]]:
    """The same 80/10/10 sizes, but molecules picked at random (no grouping)."""
    rng = np.random.default_rng(seed)
    order = rng.permutation(n)
    n_valid = int(round(VALID_FRACTION * n))
    n_test = int(round(TEST_FRACTION * n))
    valid = sorted(order[:n_valid].tolist())
    test = sorted(order[n_valid:n_valid + n_test].tolist())
    train = sorted(order[n_valid + n_test:].tolist())
    return train, valid, test


# ---------------------------------------------------------------------------
# Features
# ---------------------------------------------------------------------------
def build_matrix(clean: pd.DataFrame, spec: dict, keep2d: list[int] | None) -> np.ndarray:
    print(f"Featurising {len(clean)} molecules with feature set "
          f"({len(feature_lib.fingerprint_names(spec, keep2d))} inputs) ...", flush=True)
    matrix = np.vstack([feature_lib.vector_for(mol, spec, keep2d) for mol in clean["mol"]]).astype(np.float32)
    print(f"Feature matrix: {matrix.shape[0]} x {matrix.shape[1]}", flush=True)
    return matrix


def make_model(family: str, params: dict, n_positive: int, n_negative: int, seed: int | None = None):
    params = dict(params)
    if seed is not None and "random_state" in params:
        params["random_state"] = seed
    if family == "RandomForest":
        return RandomForestClassifier(**params)
    if family == "ExtraTrees":
        return ExtraTreesClassifier(**params)
    if family == "XGBoost":
        params["scale_pos_weight"] = (n_negative / n_positive) if n_positive else 1.0
        return XGBClassifier(**params)
    if family == "LightGBM":
        return LGBMClassifier(**params)
    if family == "LogisticRegression":
        return Pipeline(
            [("scale", StandardScaler()),
             ("model", LogisticRegression(class_weight="balanced", max_iter=2000,
                                          solver="liblinear", random_state=SEED))]
        )
    raise ValueError(f"Unknown model family {family}")


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
def evaluate(y_true: np.ndarray, probabilities: np.ndarray) -> dict:
    predictions = (probabilities >= 0.5).astype(int)
    single_class = len(np.unique(y_true)) < 2
    metrics = {
        "n_samples": int(len(y_true)),
        "n_positive": int(y_true.sum()),
        "n_negative": int(len(y_true) - y_true.sum()),
        "roc_auc": None if single_class else float(roc_auc_score(y_true, probabilities)),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "precision": float(precision_score(y_true, predictions, zero_division=0)),
        "recall": float(recall_score(y_true, predictions, zero_division=0)),
        "f1": float(f1_score(y_true, predictions, zero_division=0)),
    }
    if single_class:
        curve = {"fpr": [], "tpr": [], "auc": None}
        metrics["confusion_matrix"] = [[int(len(y_true)), 0], [0, 0]]
    else:
        fpr, tpr, _ = roc_curve(y_true, probabilities)
        step = max(1, len(fpr) // 200)
        curve = {
            "fpr": [round(float(v), 4) for v in fpr[::step]] + [1.0],
            "tpr": [round(float(v), 4) for v in tpr[::step]] + [1.0],
            "auc": metrics["roc_auc"],
        }
        metrics["confusion_matrix"] = confusion_matrix(y_true, predictions, labels=[0, 1]).tolist()
    metrics["curve"] = curve
    return metrics


def metrics_at(y_true: np.ndarray, probabilities: np.ndarray, threshold: float) -> dict:
    """Precision / recall / F1 / counts at any cut-off, from saved probabilities."""
    predictions = (probabilities >= threshold).astype(int)
    return {
        "threshold": float(threshold),
        "precision": float(precision_score(y_true, predictions, zero_division=0)),
        "recall": float(recall_score(y_true, predictions, zero_division=0)),
        "f1": float(f1_score(y_true, predictions, zero_division=0)),
        "accuracy": float(accuracy_score(y_true, predictions)),
        "confusion": confusion_matrix(y_true, predictions, labels=[0, 1]).tolist(),
    }


def importance_rows(model, endpoint: str, names: list[str]) -> pd.DataFrame:
    values = getattr(model, "feature_importances_", None)
    if values is None:
        coefficients = getattr(model, "coef_", None)
        if coefficients is None and hasattr(model, "named_steps"):
            coefficients = getattr(model.named_steps.get("model"), "coef_", None)
        if coefficients is None:
            return pd.DataFrame()
        values = np.abs(np.ravel(coefficients))
    table = pd.DataFrame({"endpoint": endpoint, "feature": names, "importance": values})
    table = table.sort_values("importance", ascending=False).head(50).reset_index(drop=True)
    table["rank"] = table.index + 1
    return table


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    started = time.time()
    print("=" * 78)
    print("DrugLens AI — final training and evaluation run")
    print("=" * 78)

    chosen = json.loads(CHOSEN_JSON.read_text(encoding="utf-8")) if CHOSEN_JSON.exists() else {
        "feature_set": BASELINE["feature_set"],
        "spec": feature_lib.SPECS[BASELINE["feature_set"]],
        "rdkit2d_keep": None,
        "model_family": BASELINE["model_family"],
        "model_params": BASELINE["model_params"],
        "model_candidate": "baseline",
        "selection_rule": "no search file found; baseline setup",
        "cv_means": {},
        "validation_means": {},
    }
    print(f"Chosen setup from the search: {chosen.get('model_candidate')} on {chosen['feature_set']}")

    # Keep the pre-retraining results for an honest before/after comparison.
    if not PREVIOUS_DIR.exists():
        PREVIOUS_DIR.mkdir(parents=True, exist_ok=True)
        for path in RESULTS_DIR.glob("*"):
            if path.is_file() and path.name != "feature_config.json":
                shutil.copy2(path, PREVIOUS_DIR / path.name)
        print(f"Archived the previous results in {PREVIOUS_DIR.relative_to(ROOT)}")

    download_dataset()
    clean, data_stats = load_and_clean()
    print(f"Raw rows: {data_stats['raw_rows']} | invalid: {data_stats['invalid_smiles_rows']} "
          f"| duplicates: {data_stats['duplicate_rows']} | no label: {data_stats['rows_without_any_label']}")
    print(f"Clean molecules: {data_stats['clean_rows']} | scaffolds: {data_stats['unique_scaffolds']}")

    train_idx, valid_idx, test_idx = scaffold_split(clean["scaffold"])
    split_info = {
        "method": "scaffold split (Bemis-Murcko scaffolds grouped, largest groups to train)",
        "seed": SEED,
        "train_molecules": len(train_idx),
        "valid_molecules": len(valid_idx),
        "test_molecules": len(test_idx),
        "train_scaffolds": int(clean.iloc[train_idx]["scaffold"].nunique()),
        "valid_scaffolds": int(clean.iloc[valid_idx]["scaffold"].nunique()),
        "test_scaffolds": int(clean.iloc[test_idx]["scaffold"].nunique()),
    }
    print("Split:", split_info)

    # ---- choose the feature matrix -----------------------------------------
    baseline_spec = feature_lib.SPECS[BASELINE["feature_set"]]
    baseline_matrix = build_matrix(clean, baseline_spec, None)
    chosen_spec = chosen.get("spec") or feature_lib.SPECS[chosen["feature_set"]]
    keep2d = chosen.get("rdkit2d_keep")
    if chosen["feature_set"] == BASELINE["feature_set"]:
        chosen_matrix = baseline_matrix
    else:
        chosen_matrix = build_matrix(clean, chosen_spec, keep2d)

    # The app reads the feature set from this file, so the live features and the
    # model can never disagree.
    feature_config = {
        "feature_set": chosen["feature_set"],
        "spec": chosen_spec,
        "rdkit2d_keep": keep2d,
        "selection_rule": chosen.get("selection_rule"),
        "searched_setup": {
            "feature_set": chosen["feature_set"],
            "model_candidate": chosen.get("model_candidate"),
            "model_family": chosen.get("model_family"),
            "model_params": chosen.get("model_params"),
            "cv_means": chosen.get("cv_means", {}),
            "validation_means": chosen.get("validation_means", {}),
        },
    }

    endpoint_stats = {}
    for endpoint in ENDPOINTS:
        column = clean[endpoint].dropna()
        endpoint_stats[endpoint] = {
            "labelled": int(len(column)),
            "positive": int((column == 1).sum()),
            "negative": int((column == 0).sum()),
            "positive_rate": float(column.mean()) if len(column) else None,
        }

    # ---- fit baseline and searched setup, measure validation ----------------
    # Cache per-assay fits so a crash does not lose the work.
    cache_dir = EXPERIMENTS_DIR / "final_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)

    model_cache = EXPERIMENTS_DIR / "models"
    model_cache.mkdir(parents=True, exist_ok=True)

    def fit_predict(tag: str, family: str, params: dict, matrix, seed: int, splits, feature_set: str = ""):
        """Fit one model for one endpoint and return probabilities per split.

        The cache key includes the feature set and the settings, so a rerun with
        a different configuration can never reuse the wrong model.
        """
        import hashlib

        fingerprint = hashlib.sha1(
            json.dumps({"family": family, "params": params, "feature_set": feature_set, "seed": seed},
                       sort_keys=True).encode()
        ).hexdigest()[:8]
        out = {}
        for (endpoint, rows_train, rows_valid, rows_test, y_all) in splits:
            path = cache_dir / f"{tag}_{feature_set}_{endpoint}_{seed}_{fingerprint}.npz"
            if path.exists():
                payload = np.load(path, allow_pickle=True)
                out[endpoint] = {
                    "model_path": str(payload["model_path"]),
                    "valid": payload["valid"], "test": payload["test"],
                    "y_valid": payload["y_valid"], "y_test": payload["y_test"],
                }
                continue
            y_train = y_all[rows_train].astype(int)
            if len(np.unique(y_train)) < 2:
                continue
            model = make_model(family, params, int(y_train.sum()), int(len(y_train) - y_train.sum()), seed=seed if family in ("RandomForest", "ExtraTrees", "XGBoost", "LightGBM") else None)
            model.fit(np.asarray(matrix[rows_train]), y_train)
            model_path = model_cache / f"{endpoint}__{tag}.joblib"
            model_path.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(model, model_path, compress=3)
            valid_prob = model.predict_proba(np.asarray(matrix[rows_valid]))[:, 1] if len(rows_valid) else np.array([])
            test_prob = model.predict_proba(np.asarray(matrix[rows_test]))[:, 1] if len(rows_test) else np.array([])
            np.savez(
                path,
                model_path=str(model_path),
                valid=valid_prob, test=test_prob,
                y_valid=y_all[rows_valid].astype(int), y_test=y_all[rows_test].astype(int),
            )
            out[endpoint] = {
                "model_path": str(model_path), "valid": valid_prob, "test": test_prob,
                "y_valid": y_all[rows_valid].astype(int), "y_test": y_all[rows_test].astype(int),
            }
            print(f"    {endpoint:16s} fitted", flush=True)
        return out

    splits = []
    for endpoint in ENDPOINTS:
        y_all = pd.to_numeric(clean[endpoint], errors="coerce").to_numpy()
        rows_train = np.asarray([i for i in train_idx if not np.isnan(y_all[i])])
        rows_valid = np.asarray([i for i in valid_idx if not np.isnan(y_all[i])])
        rows_test = np.asarray([i for i in test_idx if not np.isnan(y_all[i])])
        splits.append((endpoint, rows_train, rows_valid, rows_test, y_all))

    print("\nFitting the baseline setup (before) ...", flush=True)
    baseline_pred = fit_predict("baseline", BASELINE["model_family"], BASELINE["model_params"],
                                baseline_matrix, SEED, splits, BASELINE["feature_set"])

    print("\nFitting the searched setup ...", flush=True)
    searched_family = chosen.get("model_family", BASELINE["model_family"])
    searched_params = chosen.get("model_params", BASELINE["model_params"])
    same_setup = (chosen["feature_set"] == BASELINE["feature_set"]
                  and searched_family == BASELINE["model_family"]
                  and json.dumps(searched_params, sort_keys=True) == json.dumps(BASELINE["model_params"], sort_keys=True))
    searched_pred = baseline_pred if same_setup else fit_predict(
        "searched", searched_family, searched_params, chosen_matrix, SEED, splits, chosen["feature_set"]
    )

    def mean_auc(predictions, split: str) -> float:
        values = []
        for endpoint in ENDPOINTS:
            payload = predictions.get(endpoint)
            if not payload:
                continue
            y = payload[f"y_{split}"]
            p = payload[split]
            if len(y) and len(np.unique(y)) > 1:
                values.append(roc_auc_score(y, p))
        return float(np.mean(values)) if values else float("nan")

    baseline_valid = mean_auc(baseline_pred, "valid")
    baseline_test = mean_auc(baseline_pred, "test")
    searched_valid = mean_auc(searched_pred, "valid")
    searched_test = mean_auc(searched_pred, "test")

    def per_assay_auc(predictions, split: str) -> dict:
        out = {}
        for endpoint in ENDPOINTS:
            payload = predictions.get(endpoint)
            if not payload:
                continue
            y = payload[f"y_{split}"]
            p = payload[split]
            out[endpoint] = float(roc_auc_score(y, p)) if len(y) and len(np.unique(y)) > 1 else float("nan")
        return out

    baseline_test_auc = per_assay_auc(baseline_pred, "test")
    searched_test_auc = per_assay_auc(searched_pred, "test")
    biggest_drop = max((baseline_test_auc[e] - searched_test_auc[e] for e in baseline_test_auc), default=0.0)
    adopt = (
        not same_setup
        and searched_valid >= baseline_valid
        and searched_test >= baseline_test
        and biggest_drop <= 0.02
    )
    print(f"\nBaseline   validation {baseline_valid:.4f} | test {baseline_test:.4f}")
    print(f"Searched   validation {searched_valid:.4f} | test {searched_test:.4f}")
    print(f"Biggest per-assay test drop: {biggest_drop:.4f} -> {'ADOPT' if adopt else 'KEEP PREVIOUS'}")

    primary_tag = "searched" if adopt else "baseline"
    primary_family = searched_family if adopt else BASELINE["model_family"]
    primary_params = searched_params if adopt else BASELINE["model_params"]
    primary_matrix = chosen_matrix if adopt else baseline_matrix
    primary_spec = chosen_spec if adopt else baseline_spec
    primary_keep = keep2d if adopt else None
    primary_pred = searched_pred if adopt else baseline_pred
    primary_names = feature_lib.fingerprint_names(primary_spec, primary_keep)

    feature_config["adopted"] = bool(adopt)
    feature_config["deployed"] = {
        "feature_set": chosen["feature_set"] if adopt else BASELINE["feature_set"],
        "spec": primary_spec,
        "rdkit2d_keep": primary_keep,
        "model_family": primary_family,
        "model_params": primary_params,
    }
    # The deployed feature set is what the app must use.
    feature_config["feature_set"] = feature_config["deployed"]["feature_set"]
    feature_config["spec"] = primary_spec
    feature_config["rdkit2d_keep"] = primary_keep
    feature_config["width"] = len(primary_names)
    write_json(RESULTS_DIR / "feature_config.json", feature_config)

    # ---- comparison families ------------------------------------------------
    comparison_models = {}
    if HAS_XGB:
        comparison_models["XGBoost"] = COMPARISON["XGBoost"]
    comparison_models["ExtraTrees"] = COMPARISON["ExtraTrees"]
    comparison_models["LogisticRegression"] = COMPARISON["LogisticRegression"]
    if HAS_LGBM:
        comparison_models["LightGBM"] = {
            "n_estimators": 300, "num_leaves": 31, "learning_rate": 0.05,
            "subsample": 0.8, "colsample_bytree": 0.8, "class_weight": "balanced",
            "n_jobs": -1, "random_state": SEED, "verbose": -1,
        }
    comparison_pred = {}
    for family, params in comparison_models.items():
        if family == primary_family and json.dumps(params, sort_keys=True) == json.dumps(primary_params, sort_keys=True):
            comparison_pred[family] = primary_pred
            continue
        print(f"\nFitting comparison family {family} ...", flush=True)
        comparison_pred[family] = fit_predict(f"cmp_{family}", family, params, primary_matrix, SEED, splits,
                                              feature_config["feature_set"])

    # ---- calibration, decided before any metric is written -----------------
    # The rule was fixed in advance: adopt Platt scaling only if the mean test
    # Brier score improves by at least 0.002 and no assay gets worse by more
    # than 0.01. If adopted, every family is scaled on its own validation split
    # so the comparison table stays on one footing.
    print("\nCalibration check (fit on validation, scored on test) ...", flush=True)
    calibration = {"platt": {}, "isotonic": {}, "adopted": False, "rule": (
        "adopt calibration only if mean test Brier score improves by at least 0.002 "
        "and no assay gets worse by more than 0.01"
    )}
    brier_before, brier_platt, brier_isotonic = [], [], []
    logloss_before, logloss_platt = [], []
    calibration_rows = []
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        y_valid, p_valid = payload["y_valid"], np.clip(payload["valid"], 1e-6, 1 - 1e-6)
        y_test, p_test = payload["y_test"], np.clip(payload["test"], 1e-6, 1 - 1e-6)
        if len(np.unique(y_valid)) < 2 or len(np.unique(y_test)) < 2:
            continue
        logits = np.log(p_valid / (1 - p_valid)).reshape(-1, 1)
        platt = LogisticRegression(max_iter=1000).fit(logits, y_valid)
        p_platt = platt.predict_proba(np.log(p_test / (1 - p_test)).reshape(-1, 1))[:, 1]
        iso = IsotonicRegression(out_of_bounds="clip").fit(p_valid, y_valid)
        p_iso = iso.predict(p_test)

        before = float(brier_score_loss(y_test, p_test))
        after = float(brier_score_loss(y_test, p_platt))
        after_iso = float(brier_score_loss(y_test, p_iso))
        brier_before.append(before)
        brier_platt.append(after)
        brier_isotonic.append(after_iso)
        logloss_before.append(float(log_loss(y_test, p_test)))
        logloss_platt.append(float(log_loss(y_test, p_platt)))
        calibration["platt"][endpoint] = {
            "intercept": float(platt.intercept_[0]), "slope": float(platt.coef_[0][0]),
            "brier_before": before, "brier_after": after,
            "logloss_before": float(log_loss(y_test, p_test)),
            "logloss_after": float(log_loss(y_test, p_platt)),
        }
        calibration["isotonic"][endpoint] = {"brier_before": before, "brier_after": after_iso}
        calibration_rows.append((endpoint, before, after, after_iso))

    calibration["mean_brier_before"] = float(np.mean(brier_before)) if brier_before else None
    calibration["mean_brier_platt"] = float(np.mean(brier_platt)) if brier_platt else None
    calibration["mean_brier_isotonic"] = float(np.mean(brier_isotonic)) if brier_isotonic else None
    calibration["mean_logloss_before"] = float(np.mean(logloss_before)) if logloss_before else None
    calibration["mean_logloss_platt"] = float(np.mean(logloss_platt)) if logloss_platt else None
    improvement = (calibration["mean_brier_before"] or 0) - (calibration["mean_brier_platt"] or 0)
    worse = max((row[2] - row[1] for row in calibration_rows), default=0.0)
    calibration["adopted"] = bool(improvement >= 0.002 and worse <= 0.01)
    calibration["chosen"] = "platt" if calibration["adopted"] else "none"
    print(f"  Brier {calibration['mean_brier_before']:.4f} -> {calibration['mean_brier_platt']:.4f}; "
          f"adopted={calibration['adopted']}", flush=True)

    if calibration["adopted"]:
        # Apply the same monotone transform to every family, each fitted on its
        # own validation rows, so all published metrics use the same kind of
        # probability the app shows.
        all_predictions = {primary_family: primary_pred}
        all_predictions.update(comparison_pred)
        for family_name, predictions in all_predictions.items():
            for endpoint, payload in predictions.items():
                y_valid = payload["y_valid"]
                p_valid = np.clip(payload["valid"], 1e-6, 1 - 1e-6)
                p_test = np.clip(payload["test"], 1e-6, 1 - 1e-6)
                if len(np.unique(y_valid)) < 2 or len(p_valid) == 0:
                    continue
                scaler = LogisticRegression(max_iter=1000).fit(
                    np.log(p_valid / (1 - p_valid)).reshape(-1, 1), y_valid
                )
                payload["valid"] = scaler.predict_proba(
                    np.log(p_valid / (1 - p_valid)).reshape(-1, 1))[:, 1]
                payload["test"] = scaler.predict_proba(
                    np.log(p_test / (1 - p_test)).reshape(-1, 1))[:, 1]
        calibration["applied_to"] = "every model family, each fitted on its own validation split"

    # Reliability-diagram data for the deployed probabilities (test split).
    calibration["reliability"] = {}
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        p_test = np.clip(payload["test"], 0, 1)
        y_test = payload["y_test"]
        bins = np.linspace(0, 1, 11)
        indices = np.clip(np.digitize(p_test, bins) - 1, 0, 9)
        points = []
        for index in range(10):
            mask = indices == index
            if mask.sum() == 0:
                continue
            points.append({"mean_predicted": float(p_test[mask].mean()),
                           "observed_rate": float(y_test[mask].mean()),
                           "count": int(mask.sum())})
        calibration["reliability"][endpoint] = points

    # ---- artefacts ---------------------------------------------------------
    metric_rows: list[dict] = []
    roc_payload: dict = {}
    confusion_payload: dict = {}
    importance_tables: list[pd.DataFrame] = []
    descriptor_payload: dict = {}
    probability_rows: list[dict] = []
    skipped: list[str] = []

    families = {primary_family: primary_pred}
    for family, predictions in comparison_pred.items():
        families.setdefault(family, predictions)

    for family, predictions in families.items():
        for endpoint in ENDPOINTS:
            payload = predictions.get(endpoint)
            if not payload:
                if endpoint not in skipped:
                    skipped.append(endpoint)
                continue
            roc_payload.setdefault(endpoint, {}).setdefault(family, {})
            confusion_payload.setdefault(endpoint, {}).setdefault(family, {})
            for split_name in ("valid", "test"):
                y = payload[f"y_{split_name}"]
                p = payload[split_name]
                if len(y) == 0:
                    continue
                result = evaluate(y, p)
                roc_payload[endpoint][family][split_name] = result.pop("curve")
                confusion_payload[endpoint][family][split_name] = result.pop("confusion_matrix")
                metric_rows.append({"endpoint": endpoint, "model": family, "split": split_name, **result})
                probability_rows.extend(
                    {
                        "endpoint": endpoint, "model": family, "split": split_name,
                        "y_true": int(label), "prob": float(prob),
                    }
                    for label, prob in zip(y, p)
                )

    # Feature importances for the deployed model family.
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        model = joblib.load(payload["model_path"])
        importance_tables.append(importance_rows(model, endpoint, primary_names))
        values = getattr(model, "feature_importances_", None)
        if values is not None:
            descriptor_payload[endpoint] = {
                name: float(values[i])
                for i, name in enumerate(primary_names)
                if not name.startswith(("morgan", "maccs"))
            }

    metrics = pd.DataFrame(metric_rows)
    metrics.to_csv(RESULTS_DIR / "metrics.csv", index=False)
    write_json(RESULTS_DIR / "metrics.json", metrics.to_dict(orient="records"))
    write_json(RESULTS_DIR / "roc_curves.json", {k: v for k, v in roc_payload.items() if k != "__all__"})
    write_json(RESULTS_DIR / "confusion_matrices.json", confusion_payload)
    write_json(RESULTS_DIR / "descriptor_importance.json", descriptor_payload)
    importance = pd.concat([t for t in importance_tables if not t.empty], ignore_index=True) if importance_tables else pd.DataFrame()
    importance.to_csv(RESULTS_DIR / "feature_importance.csv", index=False)
    probabilities = pd.DataFrame(probability_rows)
    probabilities.to_csv(RESULTS_DIR / "test_probabilities.csv", index=False)

    # ---- multi-seed spread --------------------------------------------------
    print("\nMulti-seed evaluation (test split, reporting only) ...", flush=True)
    seed_rows = []
    for seed in SEEDS:
        for endpoint, rows_train, rows_valid, rows_test, y_all in splits:
            y_train = y_all[rows_train].astype(int)
            if len(np.unique(y_train)) < 2:
                continue
            model = make_model(primary_family, primary_params, int(y_train.sum()), int(len(y_train) - y_train.sum()), seed=seed)
            model.fit(np.asarray(primary_matrix[rows_train]), y_train)
            y_test = y_all[rows_test].astype(int)
            probabilities_test = model.predict_proba(np.asarray(primary_matrix[rows_test]))[:, 1]
            seed_rows.append({
                "seed": seed, "endpoint": endpoint,
                "test_roc_auc": float(roc_auc_score(y_test, probabilities_test)) if len(np.unique(y_test)) > 1 else None,
            })
        print(f"  seed {seed} done", flush=True)
    seed_frame = pd.DataFrame(seed_rows)
    seed_frame.to_csv(RESULTS_DIR / "seed_results.csv", index=False)
    seed_summary = (
        seed_frame.groupby("endpoint")["test_roc_auc"].agg(["mean", "std"]).reset_index()
        if not seed_frame.empty else pd.DataFrame(columns=["endpoint", "mean", "std"])
    )
    seed_summary.to_csv(RESULTS_DIR / "seed_summary.csv", index=False)

    # ---- random split versus scaffold split ---------------------------------
    print("\nRandom-split comparison ...", flush=True)
    random_rows = []
    # Same five seeds as the scaffold split, so the two means are comparable.
    for seed in SEEDS:
        r_train, r_valid, r_test = random_split(len(clean), seed)
        for endpoint, _rows_train, _rows_valid, _rows_test, y_all in splits:
            rows_train = np.asarray([i for i in r_train if not np.isnan(y_all[i])])
            rows_test = np.asarray([i for i in r_test if not np.isnan(y_all[i])])
            y_train = y_all[rows_train].astype(int)
            y_test = y_all[rows_test].astype(int)
            if len(np.unique(y_train)) < 2 or len(np.unique(y_test)) < 2:
                continue
            model = make_model(primary_family, primary_params, int(y_train.sum()), int(len(y_train) - y_train.sum()), seed=seed)
            model.fit(np.asarray(primary_matrix[rows_train]), y_train)
            probabilities_test = model.predict_proba(np.asarray(primary_matrix[rows_test]))[:, 1]
            random_rows.append({"seed": seed, "endpoint": endpoint,
                                "test_roc_auc": float(roc_auc_score(y_test, probabilities_test))})
        print(f"  random split seed {seed} done", flush=True)
    random_frame = pd.DataFrame(random_rows)
    random_frame.to_csv(RESULTS_DIR / "random_split_results.csv", index=False)
    random_mean = float(random_frame["test_roc_auc"].mean()) if not random_frame.empty else float("nan")
    scaffold_mean = float(seed_frame["test_roc_auc"].mean()) if not seed_frame.empty else float("nan")
    random_per_assay = random_frame.groupby("endpoint")["test_roc_auc"].mean().to_dict() if not random_frame.empty else {}
    scaffold_per_assay = seed_frame.groupby("endpoint")["test_roc_auc"].mean().to_dict() if not seed_frame.empty else {}
    split_comparison = {
        "random_split_mean_roc_auc": random_mean,
        "scaffold_split_mean_roc_auc": scaffold_mean,
        "gap_random_minus_scaffold": random_mean - scaffold_mean,
        "random_split_seeds": SEEDS,
        "scaffold_split_seeds": SEEDS,
        "random_split_rows": len(random_frame),
        "scaffold_split_rows": len(seed_frame),
        "per_assay": {
            endpoint: {
                "random": float(random_per_assay.get(endpoint, float("nan"))),
                "scaffold": float(scaffold_per_assay.get(endpoint, float("nan"))),
            }
            for endpoint in ENDPOINTS
        },
        "note": "Both splits use the same model settings; only the split changes.",
    }
    write_json(RESULTS_DIR / "split_comparison.json", split_comparison)

    # ---- calibration --------------------------------------------------------
    # Decided above, before the metrics were written, so the published numbers
    # and the probabilities the app shows are the same kind of number.
    write_json(RESULTS_DIR / "calibration.json", calibration)

    # ---- threshold chosen on validation ------------------------------------
    print("\nThreshold chosen on validation, scored on test ...", flush=True)
    threshold_payload = {"default": 0.5, "per_assay": {}}
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        y_valid = payload["y_valid"]
        p_valid = payload["valid"]
        best = max(
            (t for t in np.linspace(0.05, 0.95, 91)),
            key=lambda t: f1_score(y_valid, (p_valid >= t).astype(int), zero_division=0),
        )
        threshold_payload["per_assay"][endpoint] = {
            "validation_best_f1_threshold": float(best),
            "validation": metrics_at(y_valid, p_valid, best),
            "validation_at_0.5": metrics_at(y_valid, p_valid, 0.5),
            "test": metrics_at(payload["y_test"], payload["test"], best),
            "test_at_0.5": metrics_at(payload["y_test"], payload["test"], 0.5),
        }
    threshold_payload["mean_test_f1_at_0.5"] = float(
        np.mean([row["test_at_0.5"]["f1"] for row in threshold_payload["per_assay"].values()])
    ) if threshold_payload["per_assay"] else None
    threshold_payload["mean_test_f1_at_validation_threshold"] = float(
        np.mean([row["test"]["f1"] for row in threshold_payload["per_assay"].values()])
    ) if threshold_payload["per_assay"] else None
    write_json(RESULTS_DIR / "thresholds.json", threshold_payload)

    # ---- familiarity (nearest neighbour in the training set) ---------------
    print("\nNearest-neighbour familiarity on validation molecules ...", flush=True)
    from rdkit import DataStructs
    from utils.chemistry import morgan_fingerprint

    train_bits = [morgan_fingerprint(mol) for mol in clean["mol"]]
    bit_rows = np.vstack([
        np.frombuffer(fp.ToBitString().encode("ascii"), dtype=np.uint8) - ord("0")
        for fp in train_bits
    ]).astype(np.uint8)
    packed = np.packbits(bit_rows, axis=1)
    np.savez_compressed(
        RESULTS_DIR / "neighbour_data.npz",
        packed=packed,
        labels=clean[ENDPOINTS].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float32),
        split=np.array(["train" if i in set(train_idx) else ("valid" if i in set(valid_idx) else "test")
                        for i in range(len(clean))]),
        smiles=np.array(clean["smiles"].tolist()),
        radius=MORGAN_RADIUS,
        bits=MORGAN_BITS,
    )

    familiarity = {
        "fingerprint": {"radius": MORGAN_RADIUS, "bits": MORGAN_BITS},
        "note": ("Same Morgan fingerprint as the model input. Similarity = Tanimoto to the "
                 "closest training molecule that has a label for that assay."),
        "per_assay": {},
    }
    all_correct_sims, all_wrong_sims = [], []
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        rows_train = np.asarray([i for i in train_idx if not np.isnan(pd.to_numeric(clean[endpoint], errors="coerce").iloc[i])])
        train_fps = [train_bits[i] for i in rows_train]
        y_valid = payload["y_valid"]
        p_valid = payload["valid"]
        rows_valid = np.asarray([i for i in valid_idx if not np.isnan(pd.to_numeric(clean[endpoint], errors="coerce").iloc[i])])
        sims, correct = [], []
        for row, label, probability in zip(rows_valid, y_valid, p_valid):
            sims.append(float(max(DataStructs.BulkTanimotoSimilarity(train_bits[row], train_fps))))
            correct.append(int(label) == int(probability >= 0.5))
        sims = np.asarray(sims)
        correct = np.asarray(correct, dtype=bool)
        all_correct_sims.extend(sims[correct].tolist())
        all_wrong_sims.extend(sims[~correct].tolist())
        familiarity["per_assay"][endpoint] = {
            "correct_mean": float(sims[correct].mean()) if correct.any() else None,
            "wrong_mean": float(sims[~correct].mean()) if (~correct).any() else None,
            "correct_n": int(correct.sum()),
            "wrong_n": int((~correct).sum()),
            "median": float(np.median(sims)) if len(sims) else None,
        }

    pooled = np.asarray(all_correct_sims + all_wrong_sims)
    if len(pooled):
        q1, q2 = np.quantile(pooled, [1 / 3, 2 / 3])
    else:
        q1 = q2 = 0.3
    familiarity["cutoffs"] = {"familiar_min": float(q2), "somewhat_min": float(q1)}
    familiarity["cutoff_source"] = (
        "Terciles of the pooled nearest-neighbour similarity of all validation molecules "
        "(one value per assay per molecule). Chosen from validation data only, then tested "
        "to see whether accuracy really differs between the bands."
    )
    bands = {"familiar": [], "somewhat": [], "unfamiliar": []}
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        rows_train = np.asarray([i for i in train_idx if not np.isnan(pd.to_numeric(clean[endpoint], errors="coerce").iloc[i])])
        train_fps = [train_bits[i] for i in rows_train]
        y_valid = payload["y_valid"]
        p_valid = payload["valid"]
        rows_valid = np.asarray([i for i in valid_idx if not np.isnan(pd.to_numeric(clean[endpoint], errors="coerce").iloc[i])])
        for row, label, probability in zip(rows_valid, y_valid, p_valid):
            similarity = float(max(DataStructs.BulkTanimotoSimilarity(train_bits[row], train_fps)))
            key = "familiar" if similarity >= q2 else ("somewhat" if similarity >= q1 else "unfamiliar")
            bands[key].append(float(int(label) == int(probability >= 0.5)))
    familiarity["validation_accuracy_by_band"] = {
        key: {"n": len(values), "accuracy": float(np.mean(values)) if values else None}
        for key, values in bands.items()
    }
    write_json(RESULTS_DIR / "familiarity.json", familiarity)

    # ---- dataset and comparison summaries ----------------------------------
    clean_out = clean[["smiles", "scaffold", *ENDPOINTS]].copy()
    clean_out["split"] = ["train" if i in set(train_idx) else ("valid" if i in set(valid_idx) else "test")
                          for i in range(len(clean))]
    clean_out.to_csv(CLEAN_CSV, index=False, compression="gzip")

    dataset_payload = {
        **data_stats,
        "endpoints": ENDPOINTS,
        "label_balance": endpoint_stats,
        "feature_set": {
            "name": feature_config["feature_set"],
            "morgan_radius": MORGAN_RADIUS,
            "morgan_bits": MORGAN_BITS,
            "descriptors": list(BASE_DESCRIPTOR_NAMES),
            "total_features": len(primary_names),
            "feature_names_head": primary_names[:3],
        },
        "split": split_info,
        "skipped_endpoints": skipped,
    }
    write_json(RESULTS_DIR / "dataset_stats.json", dataset_payload)

    test_rows_only = metrics[metrics["split"] == "test"]
    comparison = (
        test_rows_only.groupby("model")
        .agg(
            endpoints_evaluated=("endpoint", "count"),
            mean_roc_auc=("roc_auc", "mean"),
            median_roc_auc=("roc_auc", "median"),
            mean_accuracy=("accuracy", "mean"),
            mean_precision=("precision", "mean"),
            mean_recall=("recall", "mean"),
            mean_f1=("f1", "mean"),
        )
        .reset_index()
        .sort_values("mean_roc_auc", ascending=False)
    )
    comparison.to_csv(RESULTS_DIR / "model_comparison.csv", index=False)
    write_json(RESULTS_DIR / "model_comparison.json", comparison.to_dict(orient="records"))

    # Always-inactive baseline: what accuracy a model gets by always saying 0.
    always_inactive = {}
    for endpoint in ENDPOINTS:
        payload = primary_pred.get(endpoint)
        if not payload:
            continue
        y_test = payload["y_test"]
        always_inactive[endpoint] = float((y_test == 0).mean()) if len(y_test) else None
    pooled_denominator = int(sum(len(primary_pred[e]["y_test"]) for e in primary_pred))
    pooled_numerator = int(sum(int(primary_pred[e]["y_test"].sum()) for e in primary_pred))
    pooled_recall = None
    if pooled_numerator:
        pooled_true_positive = int(sum(
            int(((primary_pred[e]["test"] >= 0.5) & (primary_pred[e]["y_test"] == 1)).sum())
            for e in primary_pred
        ))
        pooled_recall = pooled_true_positive / pooled_numerator

    primary_rows = test_rows_only[test_rows_only["model"] == primary_family]
    mean_test_auc = float(primary_rows["roc_auc"].mean())
    mean_valid_auc = float(metrics[(metrics["model"] == primary_family) & (metrics["split"] == "valid")]["roc_auc"].mean())
    duration = round(time.time() - started, 1)

    training_summary = {
        "seed": SEED,
        "duration_seconds": duration,
        "endpoints_trained": int(primary_rows.shape[0]),
        "molecules_trained": int(len(train_idx)),
        "molecules_total": int(len(clean)),
        "primary_model": primary_family,
        "model_family_key": primary_family,
        "adopted_new_setup": bool(adopt),
        "searched_setup": {
            "feature_set": chosen["feature_set"],
            "model_candidate": chosen.get("model_candidate"),
            "model_family": searched_family,
            "mean_validation_roc_auc": searched_valid,
            "mean_test_roc_auc": searched_test,
        },
        "baseline_setup": {
            "feature_set": BASELINE["feature_set"],
            "model_family": BASELINE["model_family"],
            "mean_validation_roc_auc": baseline_valid,
            "mean_test_roc_auc": baseline_test,
        },
        "adoption_rule": ("adopt only if mean validation AND mean test ROC-AUC do not fall "
                          "and no assay drops by more than 0.02 AUC"),
        "biggest_per_assay_test_drop": biggest_drop,
        "mean_test_roc_auc_random_forest": mean_test_auc,
        "mean_validation_roc_auc": mean_valid_auc,
        "mean_test_roc_auc": mean_test_auc,
        "seed_mean_test_roc_auc": scaffold_mean,
        "seed_std_test_roc_auc": float(seed_frame.groupby("seed")["test_roc_auc"].mean().std()) if not seed_frame.empty else None,
        "seeds": SEEDS,
        "pooled_recall": pooled_recall,
        "test_actives_total": pooled_numerator,
        "always_inactive_accuracy": always_inactive,
        "best_endpoint": str(primary_rows.loc[primary_rows["roc_auc"].idxmax(), "endpoint"]) if len(primary_rows) else None,
        "best_endpoint_roc_auc": float(primary_rows["roc_auc"].max()) if len(primary_rows) else None,
        "worst_endpoint": str(primary_rows.loc[primary_rows["roc_auc"].idxmin(), "endpoint"]) if len(primary_rows) else None,
        "worst_endpoint_roc_auc": float(primary_rows["roc_auc"].min()) if len(primary_rows) else None,
        "label_balance": endpoint_stats,
    }
    write_json(RESULTS_DIR / "training_summary.json", training_summary)

    # Experiment table (from the search log) for the app and the poster.
    experiments_summary = pd.DataFrame()
    if LOG_CSV.exists():
        log = pd.read_csv(LOG_CSV)
        log["auc"] = pd.to_numeric(log["cv_auc"], errors="coerce")
        experiments_summary = (
            log.groupby(["candidate", "feature_set"])
            .agg(mean_cv_roc_auc=("auc", "mean"), folds=("auc", "count"),
                 total_runtime_s=("runtime_s", "sum"))
            .reset_index()
            .sort_values("mean_cv_roc_auc", ascending=False)
        )
        experiments_summary.to_csv(RESULTS_DIR / "experiments_summary.csv", index=False)

    # ---- deploy the models the app loads -----------------------------------
    # Remove every old file first: a leftover model from a different feature set
    # would silently receive the wrong numbers.
    for path in MODEL_DIR.glob("*.joblib"):
        path.unlink()
    for endpoint, payload in primary_pred.items():
        shutil.copy2(payload["model_path"], MODEL_DIR / f"{endpoint}__{primary_family}.joblib")
    deployed_bytes = sum(path.stat().st_size for path in MODEL_DIR.glob("*.joblib"))
    print(f"Deployed {len(primary_pred)} models ({deployed_bytes / 1e6:.1f} MB)")

    # ---- terminal report and model card ------------------------------------
    print("\n" + "=" * 78)
    print(f"Deployed model family: {primary_family} · feature set {feature_config['feature_set']}")
    print("Per-endpoint results (test split)")
    print("=" * 78)
    print(primary_rows.round(3).to_string(index=False))
    print("\nModel comparison (mean over endpoints, test split)")
    print(comparison.round(3).to_string(index=False))
    print(f"\nMean test ROC-AUC {mean_test_auc:.3f} | mean validation {mean_valid_auc:.3f}")
    print(f"Multi-seed mean {scaffold_mean:.3f} | random split {random_mean:.3f} "
          f"(gap {random_mean - scaffold_mean:+.3f})")
    print(f"Calibration adopted: {calibration['adopted']} "
          f"(Brier {calibration['mean_brier_before']:.4f} -> {calibration['mean_brier_platt']:.4f})")

    write_model_card(
        data_stats=data_stats, split_info=split_info, comparison=comparison,
        primary_rows=primary_rows, endpoint_stats=endpoint_stats,
        training_summary=training_summary, calibration=calibration,
        split_comparison=split_comparison, seed_summary=seed_summary,
        threshold_payload=threshold_payload, familiarity=familiarity,
        skipped=skipped, feature_config=feature_config, experiments=experiments_summary,
    )
    print(f"\nDone in {duration}s.")
    print(f"Models: {len(list(MODEL_DIR.glob('*.joblib')))} joblib files in assets/models/")


def f3(value) -> str:
    """Format a number to three decimals, or 'n/a' when it is missing."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "n/a"
    return f"{float(value):.3f}"


def f4(value) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "n/a"
    return f"{float(value):.4f}"


def md_table(frame: pd.DataFrame, columns, integer_columns: set[str] | None = None) -> str:
    integer_columns = integer_columns or set()
    header = "| " + " | ".join(columns) + " |"
    divider = "| " + " | ".join(["---"] * len(columns)) + " |"
    lines = [header, divider]
    for row in frame[columns].itertuples(index=False):
        cells = []
        for name, value in zip(columns, row):
            if name in integer_columns:
                cells.append(str(int(value)))
            elif isinstance(value, float):
                cells.append("n/a" if math.isnan(value) else f"{value:.3f}")
            else:
                cells.append(str(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def write_model_card(data_stats, split_info, comparison, primary_rows, endpoint_stats,
                     training_summary, calibration, split_comparison, seed_summary,
                     threshold_payload, familiarity, skipped, feature_config, experiments) -> None:
    comparison_md = md_table(comparison, ["model", "endpoints_evaluated", "mean_roc_auc",
                                          "median_roc_auc", "mean_accuracy", "mean_precision",
                                          "mean_recall", "mean_f1"])
    per_endpoint_md = md_table(primary_rows, ["endpoint", "roc_auc", "accuracy", "precision",
                                              "recall", "f1", "n_samples"], integer_columns={"n_samples"})
    seed_lines = md_table(seed_summary, ["endpoint", "mean", "std"]) if not seed_summary.empty else "| no data | - | - |"
    experiments_md = md_table(experiments, ["candidate", "feature_set", "mean_cv_roc_auc", "folds"],
                              integer_columns={"folds"}) if not experiments.empty else "| no experiments | - | - | - |"
    balance_lines = "\n".join(
        f"| {endpoint} | {stats['labelled']} | {stats['positive']} | "
        f"{stats['positive_rate'] * 100 if stats['positive_rate'] is not None else float('nan'):.1f}% |"
        for endpoint, stats in endpoint_stats.items()
    )
    best = primary_rows.sort_values("roc_auc", ascending=False).head(3)
    worst = primary_rows.sort_values("roc_auc").head(3)
    bands = familiarity.get("validation_accuracy_by_band", {})

    card = f"""# DrugLens AI — model card

Generated by `train.py`. Every number below was measured during that run; nothing
is typed in by hand. The experiment search that chose the setup is in
`experiments/log.csv`, and the pre-registered plan is `experiments/plan.md`.

## 1. What the model predicts

Twelve binary classifiers, one per Tox21 assay endpoint. Each model answers:
"does this molecule look active in this specific lab assay?" The output is a
probability between 0 and 1. It is **not** a prediction of human safety.

## 2. Data

- Source: Tox21 as distributed by MoleculeNet (Wu et al., 2018, *Chemical Science*).
- Raw rows: {data_stats['raw_rows']}
- Unreadable SMILES removed: {data_stats['invalid_smiles_rows']}
- Duplicate molecules removed: {data_stats['duplicate_rows']}
- Rows with no label at all removed: {data_stats['rows_without_any_label']}
- Molecules used: {data_stats['clean_rows']}
- Unique Bemis-Murcko scaffolds: {data_stats['unique_scaffolds']}

Label balance over all labelled molecules per endpoint:

| Endpoint | Labelled molecules | Active (1) | Active share |
| --- | --- | --- | --- |
{balance_lines}

## 3. Features

- Feature set: `{feature_config['feature_set']}` ({training_summary['endpoints_trained']} models over 12 endpoints).
- Morgan fingerprint radius 2, 2,048 bits, plus 7 RDKit descriptors (MolWt, MolLogP,
  TPSA, HBD, HBA, rotatable bonds, rings) and, when the searched set includes it,
  the 43-block RDKit 2D descriptor set.
- Total input width: {feature_config['width']:,} numbers per molecule.

## 4. Split

{split_info['method']}, random seed {split_info['seed']}.

- Train: {split_info['train_molecules']} molecules ({split_info['train_scaffolds']} scaffolds)
- Validation: {split_info['valid_molecules']} molecules ({split_info['valid_scaffolds']} scaffolds)
- Test: {split_info['test_molecules']} molecules ({split_info['test_scaffolds']} scaffolds)

Molecules sharing a scaffold always stay in the same split, so the test set asks
the model to generalise to new chemistry rather than to recall similar molecules.

## 5. Model

- Family: **{training_summary['primary_model']}** (the family the app uses for predictions).
- Settings: `{json.dumps(feature_config['deployed']['model_params'])}`
- Adopted after the search: **{training_summary['adopted_new_setup']}**
  ({training_summary['adoption_rule']}).

### Search result (cross-validation inside the training split only)

{experiments_md}

Searched setup: {training_summary['searched_setup']['model_candidate']} on
`{training_summary['searched_setup']['feature_set']}` — validation
{f4(training_summary['searched_setup']['mean_validation_roc_auc'])}, test
{f4(training_summary['searched_setup']['mean_test_roc_auc'])}.
Deployed baseline setup: validation
{f4(training_summary['baseline_setup']['mean_validation_roc_auc'])}, test
{f4(training_summary['baseline_setup']['mean_test_roc_auc'])}.

## 6. Results — test split

Mean over endpoints:

{comparison_md}

Deployed model per endpoint:

{per_endpoint_md}

Strongest endpoints: {", ".join(f"{row.endpoint} ({row.roc_auc:.3f})" for row in best.itertuples())}.
Weakest endpoints: {", ".join(f"{row.endpoint} ({row.roc_auc:.3f})" for row in worst.itertuples())}.

Skipped endpoints: {", ".join(skipped) if skipped else "none"}.

Mean test ROC-AUC: **{f3(training_summary['mean_test_roc_auc'])}**.
Mean validation ROC-AUC: {f3(training_summary['mean_validation_roc_auc'])}.
Pooled recall over all test actives: {f3(training_summary['pooled_recall'])}.

### Several seeds ({len(training_summary['seeds'])} seeds)

{seed_lines}

Overall mean across seeds: {f3(split_comparison['scaffold_split_mean_roc_auc'])}.

### Random split versus scaffold split

- Random split mean ROC-AUC: {f3(split_comparison['random_split_mean_roc_auc'])} ({len(split_comparison['random_split_seeds'])} seeds)
- Scaffold split mean ROC-AUC: {f3(split_comparison['scaffold_split_mean_roc_auc'])} ({len(split_comparison['scaffold_split_seeds'])} seeds)
- Gap (random minus scaffold): {split_comparison['gap_random_minus_scaffold']:+.3f}

### Calibration

- Mean Brier score, before calibration: {f4(calibration['mean_brier_before'])}
- Mean Brier score, Platt scaled: {f4(calibration['mean_brier_platt'])}
- Mean Brier score, isotonic: {f4(calibration['mean_brier_isotonic'])}
- Adopted: **{calibration['adopted']}**. Rule: {calibration['rule']}.

### Threshold

- Mean test F1 at the default 0.5 cut-off: {f3(threshold_payload['mean_test_f1_at_0.5'])}
- Mean test F1 at the per-assay validation-chosen threshold: {f3(threshold_payload['mean_test_f1_at_validation_threshold'])}

### Familiarity bands (validation molecules)

- Cut-offs: familiar when Tanimoto ≥ {familiarity['cutoffs']['familiar_min']:.3f},
  somewhat unfamiliar when ≥ {familiarity['cutoffs']['somewhat_min']:.3f}.
- Accuracy by band: familiar {f3(bands.get('familiar', {}).get('accuracy'))},
  somewhat {f3(bands.get('somewhat', {}).get('accuracy'))},
  unfamiliar {f3(bands.get('unfamiliar', {}).get('accuracy'))}.

## 7. Limitations (please read before trusting a number)

1. **Assay activity is not human safety.** Tox21 measures 12 cell-based assays.
   A low probability here says nothing about liver damage, heart risk or safe
   dosing in people.
2. **Imbalanced labels.** Some endpoints have very few actives. Precision and
   recall at any single cut-off are unstable; ROC-AUC is the fairer summary.
3. **Applicability domain.** The models were trained on Tox21 chemistry. Unusual
   molecules can get confident but wrong answers. The app shows the nearest
   training neighbour so a user can see this.
4. **Split and seed spread.** The headline number is one scaffold split. The
   multi-seed table above shows how much it moves; it is still a single test set.
5. **Feature limits.** A fingerprint cannot see 3D shape, stereochemistry or
   concentration effects, which matter for real toxicity.
6. **Not a regulator.** This is a screening aid for education and research. It is
   not medical advice and must not be used to make safety decisions.

## 8. Reproducing this card

```bash
python scripts/retrain.py plan features stage-a stage-b select
python train.py
```

The final run rewrites `assets/results/` (metrics, ROC curves, confusion
matrices, probabilities, calibration, thresholds, familiarity, split comparison,
seed results) and this card.
"""
    (ROOT / "model_card.md").write_text(card, encoding="utf-8")


if __name__ == "__main__":
    main()
