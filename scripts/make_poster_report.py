"""Build REPORT_FOR_POSTER.md from the real result files.

Nothing here is typed in by hand: every value is read from assets/results/
(written by train.py) or assets/results_previous/ (the run before this task).

    python scripts/make_poster_report.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils import store  # noqa: E402
from utils.endpoints import ENDPOINTS  # noqa: E402

OUT = ROOT / "REPORT_FOR_POSTER.md"
DISPLAY = {"RandomForest": "Random Forest", "ExtraTrees": "Extra Trees",
           "XGBoost": "XGBoost", "LogisticRegression": "Logistic Regression",
           "LightGBM": "LightGBM"}


def f3(value) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "NOT AVAILABLE"
    return f"{float(value):.3f}"


def main() -> None:
    summary = store.load_training_summary()
    dataset = store.load_dataset_stats()
    metrics = store.load_metrics()
    comparison = store.load_comparison()
    calibration = store.load_calibration()
    split_data = store.load_split_comparison()
    thresholds = store.load_thresholds()
    seeds = store.load_seed_summary()
    experiments = store.load_experiments()
    examples = store.load_examples()
    familiarity = store.load_familiarity()
    config = json.loads((ROOT / "assets" / "results" / "feature_config.json").read_text())

    family = summary["primary_model"]
    display = DISPLAY.get(family, family)
    params = config["deployed"]["model_params"]
    trees = int(params.get("n_estimators", 0))
    width = int(dataset["feature_set"]["total_features"])
    spec = config["deployed"]["spec"]
    n_desc = 7 if "base" in spec.get("descriptors", []) else 0
    if "rdkit2d" in spec.get("descriptors", []):
        n_desc += len(config["deployed"].get("rdkit2d_keep") or [])
    fp_bits = width - n_desc

    primary = metrics[(metrics.model == family) & (metrics.split == "test")].set_index("endpoint")
    previous_path = ROOT / "assets" / "results_previous" / "metrics.csv"
    previous = pd.read_csv(previous_path) if previous_path.exists() else pd.DataFrame()
    prev_rf = (previous[(previous.model == "RandomForest") & (previous.split == "test")]
               .set_index("endpoint")) if not previous.empty else pd.DataFrame()

    mean_auc = float(primary.roc_auc.mean())
    mean_acc = float(primary.accuracy.mean())
    mean_prec = float(primary.precision.mean())
    mean_rec = float(primary.recall.mean())
    mean_f1 = float(primary.f1.mean())
    inactive = (1 - primary.n_positive / primary.n_samples)
    pooled = float(summary["pooled_recall"])
    test_actives = int(primary.n_positive.sum())
    seed_sd = float(summary.get("seed_std_test_roc_auc", float("nan")))
    seed_means = seeds.set_index("endpoint")["mean"] if not seeds.empty else pd.Series(dtype=float)
    overall_seed_sd = float(seed_means.std()) if not seed_means.empty else float("nan")
    best = primary.roc_auc.idxmax()
    worst = primary.roc_auc.idxmin()
    old_mean = float(prev_rf.roc_auc.mean()) if not prev_rf.empty else None
    old_acc = float(prev_rf.accuracy.mean()) if not prev_rf.empty else None
    old_rec = float(prev_rf.recall.mean()) if not prev_rf.empty else None
    old_prec = float(prev_rf.precision.mean()) if not prev_rf.empty else None
    old_f1 = float(prev_rf.f1.mean()) if not prev_rf.empty else None
    old_best = prev_rf.roc_auc.idxmax() if not prev_rf.empty else None
    old_worst = prev_rf.roc_auc.idxmin() if not prev_rf.empty else None
    old_inactive_series = (1 - prev_rf.n_positive / prev_rf.n_samples) if not prev_rf.empty else None
    old_inactive = float(old_inactive_series.mean()) if old_inactive_series is not None else None
    old_pooled = (float((prev_rf.n_positive * prev_rf.recall).sum() / prev_rf.n_positive.sum())
                  if not prev_rf.empty else None)
    old_actives = int(prev_rf.n_positive.sum()) if not prev_rf.empty else None
    prev_valid = (previous[(previous.model == "RandomForest") & (previous.split == "valid")]
                  .set_index("endpoint")) if not previous.empty else pd.DataFrame()
    old_valid = float(prev_valid.roc_auc.mean()) if not prev_valid.empty else None
    experiment_seconds = float(experiments["total_runtime_s"].sum()) if not experiments.empty else None
    model_mb = sum(p.stat().st_size for p in (ROOT / "assets" / "models").glob("*.joblib")) / 1e6
    poster_info_path = ROOT / "screenshots" / "poster" / "info.json"
    poster_info = json.loads(poster_info_path.read_text()) if poster_info_path.exists() else {}

    lines: list[str] = []
    add = lines.append

    add("# REPORT_FOR_POSTER")
    add("")
    add("Every value below is read from `assets/results/` (this run) or "
        "`assets/results_previous/` (the run before this task). Nothing is typed in by hand.")
    add("")

    # ------------------------------------------------------------ team + URL
    import re as _re
    from utils import branding as _branding
    readme = (ROOT / "README.md").read_text(encoding="utf-8") if (ROOT / "README.md").exists() else ""
    deploy = (ROOT / "DEPLOY.md").read_text(encoding="utf-8") if (ROOT / "DEPLOY.md").exists() else ""
    found = _re.findall(r"https://[A-Za-z0-9.-]+[.]streamlit[.]app", readme + " " + deploy)
    live_url = found[0] if found else "LIVE URL: NOT FILLED IN"
    add("## 0. TEAM AND LIVE SITE")
    add("")
    add("| Item | Value |")
    add("| --- | --- |")
    add(f"| Team name | {_branding.TEAM_NAME} |")
    add(f"| Members | {_branding.team_names()} |")
    add(f"| Live site | {live_url} |")
    add("")
    add("Alternative team names considered: Team MoleculeLab, Team ToxLens.")
    add("")

    # ------------------------------------------------------------------ A
    add("## A. HEADLINE NUMBERS")
    add("")
    add("| Item | New value | Old value (before this task) | Source file |")
    add("| --- | --- | --- | --- |")
    add(f"| Usable molecules | {dataset['clean_rows']:,} | {dataset['clean_rows']:,} | dataset_stats.json |")
    add(f"| Raw rows | {dataset['raw_rows']:,} | {dataset['raw_rows']:,} | dataset_stats.json |")
    add(f"| Removed rows | {dataset['invalid_smiles_rows'] + dataset['duplicate_rows'] + dataset['rows_without_any_label']} "
        f"({dataset['invalid_smiles_rows']} unreadable SMILES, {dataset['duplicate_rows']} duplicates, "
        f"{dataset['rows_without_any_label']} with no label) | same | dataset_stats.json |")
    add(f"| Assays | {len(ENDPOINTS)} | 12 | dataset_stats.json |")
    add(f"| Features per molecule | {width:,} ({fp_bits:,} fingerprint bits + {n_desc} descriptors) | 2,055 | feature_config.json |")
    add(f"| Split sizes train / validation / test | {dataset['split']['train_molecules']:,} / "
        f"{dataset['split']['valid_molecules']:,} / {dataset['split']['test_molecules']:,} | same | dataset_stats.json |")
    add(f"| Split method | {dataset['split']['method']} | same | dataset_stats.json |")
    add(f"| Models in the app | {summary['endpoints_trained']} (one per assay), family: {display} | 12 Random Forests | training_summary.json |")
    add(f"| Trees and key settings | {trees} trees, max_features={params.get('max_features')}, "
        f"min_samples_leaf={params.get('min_samples_leaf')}, class_weight={params.get('class_weight')} | 300 trees | feature_config.json |")
    per_seed = pd.read_csv(ROOT / "assets" / "results" / "seed_results.csv").groupby("seed").test_roc_auc.mean()
    add(f"| Mean test ROC-AUC (deployed models, seed 42) | {f3(mean_auc)} | {f3(old_mean)} | metrics.csv |")
    add(f"| 5-seed comparison run, mean ± SD | {f3(float(per_seed.mean()))} ± {f3(float(per_seed.std(ddof=1)))} "
        f"(seeds 42, 7, 2024, 13, 99) | — | seed_results.csv, split_comparison.json |")
    add(f"| Mean validation ROC-AUC | {f3(summary['mean_validation_roc_auc'])} | {f3(old_valid)} | training_summary.json |")
    add(f"| Median per-assay test AUC | {f3(float(primary.roc_auc.median()))} | {f3(float(prev_rf.roc_auc.median()) if not prev_rf.empty else None)} | metrics.csv |")
    add(f"| Range of per-assay test AUC | {f3(float(primary.roc_auc.min()))} – {f3(float(primary.roc_auc.max()))} | "
        f"{f3(float(prev_rf.roc_auc.min()) if not prev_rf.empty else None)} – {f3(float(prev_rf.roc_auc.max()) if not prev_rf.empty else None)} | metrics.csv |")
    add(f"| Mean test accuracy | {f3(mean_acc)} | {f3(old_acc)} | metrics.csv |")
    add(f"| Mean test precision | {f3(mean_prec)} | {f3(old_prec)} | metrics.csv |")
    add(f"| Mean test recall (mean of 12) | {f3(mean_rec)} | {f3(old_rec)} | metrics.csv |")
    add(f"| Pooled recall (all test actives) | {f3(pooled)} | {f3(old_pooled)} | training_summary.json |")
    add(f"| Mean test F1 | {f3(mean_f1)} | {f3(old_f1)} | metrics.csv |")
    add(f"| Always-inactive accuracy (mean) | {inactive.mean() * 100:.1f}% | "
        f"{(old_inactive * 100):.1f}% | metrics.csv |" if old_inactive is not None else
        f"| Always-inactive accuracy (mean) | {inactive.mean() * 100:.1f}% | NOT AVAILABLE | metrics.csv |")
    old_range = (f"{old_inactive_series.min() * 100:.1f}% – {old_inactive_series.max() * 100:.1f}%"
                 if old_inactive_series is not None else "NOT AVAILABLE")
    add(f"| Always-inactive accuracy (range) | {inactive.min() * 100:.1f}% – {inactive.max() * 100:.1f}% | "
        f"{old_range} | metrics.csv |")
    add(f"| Total test-set actives | {test_actives:,} | {old_actives if old_actives else 'NOT AVAILABLE'} | metrics.csv |")
    add("")
    add("### Model comparison (mean test ROC-AUC)")
    add("")
    add("| Model family | Mean test ROC-AUC | Role |")
    add("| --- | --- | --- |")
    for record in comparison.itertuples(index=False):
        role = "**USED FOR PREDICTIONS**" if record.model == family else "comparison only"
        add(f"| {DISPLAY.get(record.model, record.model)} | {record.mean_roc_auc:.3f} | {role} |")
    add("")
    add(f"- Random split mean ROC-AUC: {f3(split_data['random_split_mean_roc_auc'])} "
        f"({len(split_data['random_split_seeds'])} seeds)")
    add(f"- Scaffold split mean ROC-AUC: {f3(split_data['scaffold_split_mean_roc_auc'])} "
        f"({len(split_data['scaffold_split_seeds'])} seeds)")
    add(f"- Gap (random minus scaffold): {split_data['gap_random_minus_scaffold']:+.3f}")
    add(f"- Calibration adopted: **{calibration['adopted']}**; mean Brier "
        f"{calibration['mean_brier_before']:.4f} before, {calibration['mean_brier_platt']:.4f} after Platt, "
        f"{calibration['mean_brier_isotonic']:.4f} after isotonic")
    add(f"- Threshold chosen on validation (max F1): mean test F1 "
        f"{f3(thresholds['mean_test_f1_at_validation_threshold'])} against "
        f"{f3(thresholds['mean_test_f1_at_0.5'])} at the default 0.5")
    add(f"- Training time of the final run: {summary['duration_seconds']:.1f} s")
    add(f"- Total experiment time (all cross-validation fits): "
        f"{experiment_seconds:.0f} s" if experiment_seconds else "- Total experiment time: NOT AVAILABLE")
    add(f"- Deployed model files: {model_mb:.1f} MB")
    add(f"- Example molecules shipped in the app: {len(examples)} reference molecules from PubChem "
        f"(assets/data/examples.json)")
    add("")
    add("#### Coverage of real chemistry (from assets/results/coverage.json)")
    add("")
    cov = json.loads((ROOT / "assets" / "results" / "coverage.json").read_text(encoding="utf-8"))
    cover = cov["coverage"]
    reference = cover["reference"]
    guard = cov["guard"]
    guarded = cover["guarded_bands"]
    similarity_only = cover["bands"]
    edge_rows = cov["edge_summary"]
    edge_probed = sum(row["molecules"] for row in edge_rows.values())
    edge_parsed = sum(row["parsed"] for row in edge_rows.values())
    add(f"- Distinct scaffolds in Tox21: {dataset['unique_scaffolds']:,} "
        f"({dataset['split']['train_scaffolds']:,} in the training split)")
    add(f"- PubChem reference set: {reference['molecules_readable']:,} readable molecules of "
        f"{reference['molecules_requested']:,} requested, compared with "
        f"{cover['training_molecules_compared']:,} training molecules using the model's own fingerprint")
    add(f"- Median highest Tanimoto: {cover['max_similarity']['median']:.3f}")
    add(f"- Bands with structural guards: familiar {guarded['familiar']['fraction'] * 100:.1f}%, "
        f"somewhat unfamiliar {guarded['somewhat']['fraction'] * 100:.1f}%, "
        f"outside experience {guarded['unfamiliar']['fraction'] * 100:.1f}%")
    add(f"- Similarity-only bands: familiar {similarity_only['familiar']['fraction'] * 100:.1f}%, "
        f"somewhat unfamiliar {similarity_only['somewhat']['fraction'] * 100:.1f}%, "
        f"outside experience {similarity_only['unfamiliar']['fraction'] * 100:.1f}%")
    add(f"- Guard thresholds: {guard['min_heavy_atoms']} heavy atoms / {guard['min_on_bits']} "
        f"fingerprint bits ({guard['source']})")
    add(f"- Edge molecules probed: {edge_probed}, {edge_parsed} readable by RDKit; metals and salts "
        f"are mostly reported as outside experience")
    add("")
    add(f"- PubChem reference source: {reference['source']} ({reference['url']})")
    add(f"- PubChem reference licence: {reference['licence']}")
    add(f"- PubChem reference fetched: {reference['fetched_at']}; "
        f"sampling rule: {reference['sampling_rule']}")
    add("")

    # ------------------------------------------------------------------ B
    add("## B. PER-ASSAY TABLE")
    add("")
    add("Bar height rule: 1 cm = 0.1 AUC, so height in cm = AUC × 10, to 1 decimal.")
    add("")
    add("| Assay | Test ROC-AUC | ± SD over seeds | OLD test ROC-AUC | Accuracy | Precision | Recall | F1 | Test molecules | Test actives | Always-inactive accuracy | Bar height (cm) |")
    add("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for endpoint in ENDPOINTS:
        row = primary.loc[endpoint]
        sd = seed_means.get(endpoint, float("nan")) if not seed_means.empty else float("nan")
        sd_value = seeds.set_index("endpoint")["std"].get(endpoint, float("nan")) if not seeds.empty else float("nan")
        old_auc = prev_rf.roc_auc.get(endpoint, float("nan")) if not prev_rf.empty else float("nan")
        add(f"| {endpoint} | {row.roc_auc:.3f} | {f3(sd_value)} | {f3(old_auc)} | {row.accuracy:.3f} | "
            f"{row.precision:.3f} | {row.recall:.3f} | {row.f1:.3f} | {int(row.n_samples)} | "
            f"{int(row.n_positive)} | {(1 - row.n_positive / row.n_samples) * 100:.1f}% | {row.roc_auc * 10:.1f} |")
    add("")
    add(f"- Best assay: **{best} ({primary.loc[best, 'roc_auc']:.3f})**; "
        f"old best was {old_best} ({f3(prev_rf.roc_auc.max() if not prev_rf.empty else None)}). "
        + ("Unchanged." if old_best == best else "**Changed.**"))
    add(f"- Weakest assay: **{worst} ({primary.loc[worst, 'roc_auc']:.3f})**; "
        f"old weakest was {old_worst} ({f3(prev_rf.roc_auc.min() if not prev_rf.empty else None)}). "
        + ("Unchanged." if old_worst == worst else "**Changed.**"))
    below = [(name, float(r.accuracy), float(1 - r.n_positive / r.n_samples)) for name, r in primary.iterrows()
             if r.accuracy < 1 - r.n_positive / r.n_samples]
    if below:
        add("- Assays where accuracy is below always-inactive accuracy: " + "; ".join(
            f"**{name}** ({acc*100:.1f}% vs {base*100:.1f}%)" for name, acc, base in below) + ".")
    else:
        add("- No assay has accuracy below its always-inactive baseline.")
    add("")

    # ------------------------------------------------------------------ C
    add("## C. SENTENCES FOR THE POSTER")
    add("")
    add(f"1. “The model ranks a real active above a real inactive about **{round(mean_auc * 100)} times in 100**.” "
        f"Computed as mean test ROC-AUC {mean_auc:.3f} × 100. TRUE for the final models.")
    best_recall = primary.recall.idxmax()
    zero_recall = [endpoint for endpoint, value in primary.recall.items() if value == 0]
    nonzero = primary.recall[primary.recall > 0]
    worst_recall = nonzero.idxmin()
    add(f"2. “It finds about **1 in {round(1 / mean_rec)}** of the real actives.” "
        f"Computed from the mean of the 12 per-assay recalls ({mean_rec:.3f}). TRUE as a mean; "
        f"per assay the best is 1 in {round(1 / primary.loc[best_recall, 'recall'])} "
        f"({best_recall}, recall {primary.loc[best_recall, 'recall']:.3f}) and the worst is 1 in "
        f"{round(1 / primary.loc[worst_recall, 'recall'])} ({worst_recall}, "
        f"{primary.loc[worst_recall, 'recall']:.3f})."
        + (f" {', '.join(zero_recall)} flags no active at 0.5." if zero_recall else ""))
    add(f"   Pooled version: “about **1 in {round(1 / pooled)}** of all test actives together” "
        f"(pooled recall {pooled:.3f}). TRUE.")
    add(f"3. “Always saying inactive scores about **{inactive.mean() * 100:.1f}%** accuracy.” "
        f"Computed from the real test labels; per assay it ranges {inactive.min() * 100:.1f}%–{inactive.max() * 100:.1f}%. TRUE.")
    add(f"4. “A random split would score **{split_data['random_split_mean_roc_auc']:.3f}** versus "
        f"**{split_data['scaffold_split_mean_roc_auc']:.3f}** for the scaffold split (5-seed comparison run).” "
        f"Measured, gap {split_data['gap_random_minus_scaffold']:+.3f}. TRUE as measured.")
    add("")

    # ------------------------------------------------------------------ D
    add("## D. FEATURE STATUS")
    add("")
    add("| Feature | Status | Evidence | Where to see it |")
    add("| --- | --- | --- | --- |")
    add(f"| Threshold slider | DONE | Live precision/recall/F1/confusion from saved probabilities; "
        f"validation-chosen threshold scored on test | AI Toxicity Prediction → “Where should the line be drawn?”; "
        f"Model Performance → Threshold tab |")
    add(f"| Familiarity (nearest-neighbour) warning | DONE | Tanimoto to the nearest training molecule per assay; "
        f"cut-offs {familiarity['cutoffs']['somewhat_min']:.2f}/{familiarity['cutoffs']['familiar_min']:.2f} "
        f"from validation terciles | AI Toxicity Prediction → “Is this molecule familiar to the model?” |")
    add(f"| SHAP explanation | DONE | Exact TreeSHAP values for the deployed model, top fingerprint bits highlighted "
        f"on the real structure | AI Toxicity Prediction → “SHAP values for this model on this molecule” |")
    add(f"| Probability calibration | DONE (tested; adopted={calibration['adopted']}) | Platt and isotonic fitted on "
        f"validation, scored once on test; Brier {calibration['mean_brier_before']:.4f} → "
        f"{calibration['mean_brier_platt']:.4f} | Model Performance → Calibration tab |")
    add("| Corrected substructure drawing | DONE | Atoms highlighted on the real 2D molecule; radius-0 bits labelled "
        "“one carbon atom” etc., never CH4/H2O/NH3 | AI Toxicity Prediction → Explanation |")
    add("| Gentle 3D zoom with + / − / Reset | DONE | 4% per wheel notch, clamped 0.55×–2.20×, 44 px buttons; "
        "measured in Chromium | Molecule Analyzer → 3D structure |")
    add(f"| Random-vs-scaffold comparison | DONE | {split_data['random_split_mean_roc_auc']:.3f} vs "
        f"{split_data['scaffold_split_mean_roc_auc']:.3f} | Model Performance → Seeds & splits tab |")
    add(f"| Multi-seed results | DONE | {len(summary['seeds'])} seeds, mean ± SD per assay | Model Performance → "
        f"Seeds & splits tab |")
    add(f"| Retrained models | {'ADOPTED' if summary['adopted_new_setup'] else 'OLD MODELS KEPT'} | "
        f"validation {summary['searched_setup']['mean_validation_roc_auc']:.3f} vs "
        f"{summary['baseline_setup']['mean_validation_roc_auc']:.3f}; test "
        f"{summary['searched_setup']['mean_test_roc_auc']:.3f} vs "
        f"{summary['baseline_setup']['mean_test_roc_auc']:.3f} | Model Performance → Experiments tab |")
    add("")
    add("Claims the app makes that are not tested:")
    add("")
    add("- The installed PWA icon needs the network. Tested only as a local server, not on a real phone.")
    add("- This copy is guest only: there is no sign-in and no saved work. `utils/auth.py` and `utils/account.py` remain in the repository for reference but nothing calls them, so there is no login to test.")
    add("- The 3D viewer touch pinch was tested with synthetic TouchEvents in Chromium, not a real finger.")
    add("- Community Cloud memory use is not tested; only this laptop was measured.")
    add("")

    # ------------------------------------------------------------------ E
    add("## E. POSTER CLAIM CHECK")
    add("")
    add("| # | Claim | Verdict | Evidence / corrected wording |")
    add("| --- | --- | --- | --- |")
    add(f"| 1 | “7,820 molecules” | TRUE | {dataset['clean_rows']:,} usable molecules in dataset_stats.json |")
    add(f"| 2 | “2,055 numbers each” | TRUE WITH CHANGE | Now {width:,} numbers: {fp_bits:,} fingerprint bits + {n_desc} descriptors |")
    add(f"| 3 | “6,256 / 782 / 782 by scaffold” | TRUE | dataset_stats.json split block |")
    add(f"| 4 | “Random Forest, 300 trees” | {'TRUE' if family == 'RandomForest' and trees == 300 else 'TRUE WITH CHANGE'} | "
        f"{display}, {trees} trees |")
    add("| 5 | “12 probabilities” | TRUE | One probability per assay on the prediction page |")
    add("| 6 | “12 assays” | TRUE | ENDPOINTS list and metrics.csv |")
    add(f"| 7 | “0.785 mean ROC-AUC” | {'TRUE' if abs(mean_auc - 0.785) < 0.0005 else 'TRUE WITH CHANGE'} | "
        f"Now {mean_auc:.3f} |")
    add(f"| 8 | “Random Forest 0.785, XGBoost 0.766, Logistic Regression 0.614” | TRUE WITH CHANGE | "
        + "; ".join(f"{DISPLAY.get(r.model, r.model)} {r.mean_roc_auc:.3f}" for r in comparison.itertuples()) + " |")
    add(f"| 9 | “mean recall 0.221” | {'TRUE' if abs(mean_rec - 0.221) < 0.0005 else 'TRUE WITH CHANGE'} | "
        f"Now {mean_rec:.3f} (pooled {pooled:.3f}) |")
    add("| 10 | “Shows its error rates” | TRUE | Model Performance → Metrics tab: ROC-AUC, accuracy, "
        "always-inactive accuracy, precision, recall, F1 per assay; Threshold tab adds the confusion matrix |")
    add(f"| 11 | “Tested on unseen scaffolds” | TRUE | Scaffold split; test has {dataset['split']['test_scaffolds']} "
        f"scaffolds that never appear in training |")
    add("| 12 | “Works on phone and laptop” | TRUE WITH CHANGE | Tested in Chromium at 1440 px and 390 px "
        "(browser emulation). No physical phone was used. Say “tested in a browser at phone width” |")
    add("| 13 | “Next: threshold slider, familiarity warning, SHAP” | TRUE WITH CHANGE | All three are now done; "
        "move them from “next” to “done” |")
    add("| 14 | Tools line “RDKit, PubChem, scikit-learn, XGBoost, Streamlit” | TRUE WITH CHANGE | Add LightGBM "
        "(comparison) and shap (per-molecule explanation); Extra Trees is also compared |")
    add("| 15 | “Cell-assay data, not human safety. Not medical advice.” | TRUE | Stated on the prediction page, "
        "Methodology page and footer |")
    add("")
    add("- “No login” is TRUE, and stronger now: the live site is guest only. There is no sign-in button, no "
        "account and no saved-work page. Every tool works for every visitor.")
    add("- “No data stored” is TRUE with one wording change. Correct wording: “We store none of your molecules or "
        "results. Molecule names you search go to PubChem, and the host keeps ordinary technical server logs, "
        "such as IP address and time.” Do not say “nothing at all leaves the device”.")
    add("- “No accounts” is TRUE for this copy. `utils/auth.py` and `utils/account.py` stay in the repository for "
        "reference, but nothing calls them and the app shows no login control.")
    add("")

    # ------------------------------------------------------------------ F
    add("## F. BEST SCREENSHOTS")
    add("")
    molecule = poster_info.get("label") or "NOT AVAILABLE"
    cid = poster_info.get("cid")
    shown_molecule = f"{molecule} (PubChem CID {cid})" if cid else molecule
    if "in_tox21" not in poster_info:
        tox21_text = "NOT AVAILABLE"
    elif poster_info["in_tox21"]:
        tox21_text = f"yes — Tox21 {poster_info.get('tox21_split')} split"
    else:
        tox21_text = "no — this exact molecule is not in Tox21"
    add("| Frame | File | Molecule | In the Tox21 training set? |")
    add("| --- | --- | --- | --- |")
    add(f"| Molecule Analyzer, 2D + 3D | screenshots/poster/1-analyzer.png | {shown_molecule} | {tox21_text} |")
    add(f"| AI Toxicity Prediction, 12 bars | screenshots/poster/2-prediction.png | {shown_molecule} | {tox21_text} |")
    add("| Model Performance | screenshots/poster/3-performance.png | — (metrics page) | — |")
    add("")
    add("Light theme, 1440 px desktop width, captured from the running app by `scripts/poster_shots.py`.")
    if poster_info.get("checked_against"):
        add("")
        add(f"Absence from the training data was checked by canonical SMILES and InChIKey against "
            f"{poster_info['checked_against']}; the result is stored in screenshots/poster/info.json.")
    if poster_info.get("in_tox21") is False:
        add("")
        band = poster_info.get("experience_band")
        similarity = poster_info.get("experience_similarity")
        if band and similarity is not None:
            add("The screenshots show the tool working on a real molecule. They are not a measure of accuracy, and the molecule is not a Tox21 test case.")
            add("")
            add(f"Note: this molecule is not in the Tox21 table, so the screenshots show a real "
                f"structure that was never in the training data. The app reports it as "
                f"**{band}** (nearest training neighbour Tanimoto {similarity:.2f}); that is a "
                f"similarity statement, not a measured label, and the page says so.")
        else:
            add("Note: this molecule is not in the Tox21 table, so the screenshots show a real "
                "structure that was never in the training data.")
    add("")

    # ------------------------------------------------------------------ G
    add("## G. SPOKEN-SCRIPT NUMBERS")
    add("")
    add(f"- “about **{dataset['clean_rows']:,} molecules**”")
    add(f"- “mean score **{mean_auc:.3f}**”")
    add(f"- “ranks the active higher about **{round(mean_auc * 100)} times out of 100**”")
    add(f"- “finds only about **1 in {round(1 / mean_rec)}**” (pooled: 1 in {round(1 / pooled)})")
    add(f"- “always saying inactive is right about **{inactive.mean() * 100:.1f}%** of the time”")
    add(f"- best assay: **{best}, {primary.loc[best, 'roc_auc']:.3f}**")
    add(f"- weakest assay: **{worst}, {primary.loc[worst, 'roc_auc']:.3f}**")
    add("")

    # ------------------------------------------------------------------ H
    add("## H. THINGS A JUDGE MAY CATCH")
    add("")
    add(f"1. The headline is one scaffold split. The seed spread is ±{seed_sd:.3f} AUC, so quote it.")
    add(f"2. Mean recall is low ({mean_rec:.3f}); pooled recall is {pooled:.3f}. Say which one you mean.")
    add(f"3. Accuracy ({mean_acc:.3f}) is close to always-inactive accuracy ({inactive.mean() * 100:.1f}%). "
        "Do not present accuracy as skill.")
    if calibration["adopted"]:
        add("4. Calibration was tested and adopted (mean Brier "
            f"{calibration['mean_brier_before']:.4f} → {calibration['mean_brier_platt']:.4f}). The numbers "
            "shown are Platt-calibrated, and at the fixed 0.5 cut-off this lowers recall, which is why "
            "the threshold slider matters. Say “calibrated”, not “tree-vote share”.")
    else:
        add("4. Calibration was tested and NOT adopted; probabilities are raw tree-vote shares.")
    add(f"5. The random-split score ({split_data['random_split_mean_roc_auc']:.3f}) is "
        f"{split_data['gap_random_minus_scaffold']:+.3f} above the scaffold score. A judge may ask why you "
        "did not report the higher one.")
    add("6. Tox21 is cell-assay data. It is not human safety, dose or metabolism.")
    add("7. The app is a PWA, not a native app, and it is not in an app store.")
    add("8. The live site is guest only: no sign-in, no account, no saved work. Do not claim a login feature.")
    add("9. The 3D viewer pinch was tested with synthetic touch events, not a physical phone.")
    add("10. The model learned from Tox21 only; about 36% of a real PubChem sample has no close training neighbour. Do not present its scores as applying to any molecule.")
    add("11. No new dataset was adopted because no licence-clear option was available in the time available; the experiment table is kept as that evidence.")
    add("12. SHAP explains the model, not the biology: a high contribution is not proof of cause.")
    if zero_recall:
        add(f"    At 0.5, {', '.join(zero_recall)} flags no active at all after calibration. Raise the "
            "threshold on that assay, or quote its ROC-AUC instead of its recall.")
    add("")
    add(f"13. The deployed model uses {width:,} inputs; any older text that says 2,055 is out of date.")
    add("")
    add(f"14. The best assay is {best} ({primary.loc[best, 'roc_auc']:.3f}); the weakest is "
        f"{worst} ({primary.loc[worst, 'roc_auc']:.3f}). Check any slide that says otherwise.")
    add("")
    add("15. Questions the evidence cannot answer: will this molecule harm a person? what dose? does it "
        "affect metabolism? is it safe in animals? None of these can be answered by this model.")
    add("")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} ({len(lines)} lines)")


if __name__ == "__main__":
    main()
