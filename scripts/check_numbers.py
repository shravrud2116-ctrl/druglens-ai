"""Check that every document uses the numbers in the result files.

The app reads assets/results/ directly, so it cannot drift. The documents can,
so this script compares them with the same files.

Run after train.py and after the documents are updated:

    python scripts/check_numbers.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils import store  # noqa: E402
from utils.endpoints import ENDPOINTS  # noqa: E402

DOCS = {
    "README.md": ROOT / "README.md",
    "model_card.md": ROOT / "model_card.md",
    "PROGRESS.md": ROOT / "PROGRESS.md",
    "DATA_CARD.md": ROOT / "DATA_CARD.md",
    "docs/guide.html": ROOT / "docs" / "guide.html",
    "docs/GLOSSARY.md": ROOT / "docs" / "GLOSSARY.md",
    "docs/easy_guide.html": ROOT / "docs" / "easy_guide.html",
    "REPORT_FOR_POSTER.md": ROOT / "REPORT_FOR_POSTER.md",
}

# The 12 per-assay test-active counts, in ENDPOINTS order. They must match
# metrics.csv and they must add up to 464.
DOCUMENTED_TEST_ACTIVES = [22, 14, 54, 25, 61, 29, 21, 85, 21, 40, 57, 35]
FAILURES: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    print(f"[{'PASS' if condition else 'FAIL'}] {label}" + (f" — {detail}" if detail else ""))
    if not condition:
        FAILURES.append(label)


def main() -> None:
    summary = store.load_training_summary()
    dataset = store.load_dataset_stats()
    metrics = store.load_metrics()
    config = json.loads((ROOT / "assets" / "results" / "feature_config.json").read_text())
    family = summary["primary_model"]
    primary = metrics[(metrics.model == family) & (metrics.split == "test")]
    mean_auc = float(primary.roc_auc.mean())
    mean_acc = float(primary.accuracy.mean())
    mean_rec = float(primary.recall.mean())
    pooled = float(summary["pooled_recall"])
    inactive = float((1 - primary.n_positive / primary.n_samples).mean())
    best = primary.loc[primary.roc_auc.idxmax()]
    worst = primary.loc[primary.roc_auc.idxmin()]
    width = int(dataset["feature_set"]["total_features"])
    split = dataset["split"]
    trees = int(config["deployed"]["model_params"].get("n_estimators", 0))
    examples = len(store.load_examples())
    coverage = store.load_coverage()
    cover = coverage["coverage"]
    guarded = cover["guarded_bands"]
    similarity_only = cover["bands"]
    reference = cover["reference"]

    tokens = {
        "mean AUC": f"{mean_auc:.3f}",
        "mean accuracy": f"{mean_acc:.3f}",
        "mean recall": f"{mean_rec:.3f}",
        "pooled recall": f"{pooled:.3f}",
        "always-inactive": f"{inactive:.3f}",
        "always-inactive percent": f"{inactive * 100:.1f}%",
        "best assay": f"{best.endpoint} ({best.roc_auc:.3f})",
        "worst assay": f"{worst.endpoint} ({worst.roc_auc:.3f})",
        "dataset size": f"{dataset['clean_rows']:,}",
        "dataset size plain": f"{dataset['clean_rows']}",
        "raw rows": f"{dataset['raw_rows']:,}",
        "feature width": f"{width:,}",
        "train size": f"{split['train_molecules']:,}",
        "test size": f"{split['test_molecules']:,}",
        "trees": f"{trees} trees",
        "reference molecules": f"{examples} reference",
        "test actives": str(int(primary.n_positive.sum())),
        "coverage familiar": f"{guarded['familiar']['fraction'] * 100:.1f}%",
        "coverage somewhat": f"{guarded['somewhat']['fraction'] * 100:.1f}%",
        "coverage outside": f"{guarded['unfamiliar']['fraction'] * 100:.1f}%",
        "coverage familiar similarity-only": f"{similarity_only['familiar']['fraction'] * 100:.1f}%",
        "coverage outside similarity-only": f"{similarity_only['unfamiliar']['fraction'] * 100:.1f}%",
        "coverage median tanimoto": f"{cover['max_similarity']['median']:.3f}",
        "pubchem readable": f"{reference['molecules_readable']:,}",
        "training compared": f"{cover['training_molecules_compared']:,}",
        "guard thresholds": (f"{coverage['guard']['min_heavy_atoms']} heavy atoms"
                             f" / {coverage['guard']['min_on_bits']} fingerprint bits"),
    }
    print("Canonical values from assets/results/:")
    for name, value in tokens.items():
        print(f"  {name:22s} {value}")

    coverage_keys = ["coverage familiar", "coverage somewhat", "coverage outside",
                     "coverage median tanimoto", "pubchem readable", "training compared",
                     "guard thresholds"]
    required = {
        "README.md": ["mean AUC", "feature width", "dataset size", "mean recall", "always-inactive",
                      "pooled recall"],
        "model_card.md": ["mean AUC", "feature width", "dataset size plain", "mean recall",
                          "pooled recall", *coverage_keys],
        "PROGRESS.md": ["mean AUC", "dataset size"],
        "DATA_CARD.md": ["dataset size", "train size", "test size", *coverage_keys],
        "docs/guide.html": ["mean AUC", "feature width", "dataset size", "train size", "test size",
                            "mean recall", "best assay"],
        "docs/easy_guide.html": ["mean AUC", "feature width", "dataset size", "train size",
                                "test size", "mean recall", "pooled recall", "best assay",
                                "always-inactive percent", "trees", "reference molecules"],
        "docs/GLOSSARY.md": ["mean AUC", "pooled recall", "coverage familiar", "coverage somewhat",
                             "coverage outside", "coverage familiar similarity-only",
                             "coverage outside similarity-only", "coverage median tanimoto",
                             "pubchem readable", "training compared", "guard thresholds"],
        "REPORT_FOR_POSTER.md": ["mean AUC", "feature width", "dataset size", "train size", "test size",
                                 "mean recall", "pooled recall", "always-inactive percent", "best assay",
                                 "worst assay", "trees", "reference molecules", "test actives",
                                 *coverage_keys],
    }

    print("\nDocument check:")
    for doc, keys in required.items():
        path = DOCS[doc]
        if not path.exists():
            check(f"{doc} exists", False)
            continue
        text = path.read_text(encoding="utf-8")
        missing = [key for key in keys if tokens[key] not in text]
        check(f"{doc} uses the current numbers", not missing,
              "missing: " + ", ".join(f"{key}={tokens[key]}" for key in missing))

    print("\nPer-assay test-active check:")
    actives_by_assay = primary.set_index("endpoint")["n_positive"]
    found_actives = [int(actives_by_assay.get(endpoint, -1)) for endpoint in ENDPOINTS]
    check("metrics.csv per-assay test actives match the documented list",
          found_actives == DOCUMENTED_TEST_ACTIVES,
          f"{found_actives} vs {DOCUMENTED_TEST_ACTIVES}")
    check("per-assay test actives sum to 464",
          sum(found_actives) == 464 and sum(DOCUMENTED_TEST_ACTIVES) == 464,
          " + ".join(str(value) for value in found_actives) + f" = {sum(found_actives)}")
    if DOCS["REPORT_FOR_POSTER.md"].exists():
        check("REPORT_FOR_POSTER.md states the 464 total",
              "464" in DOCS["REPORT_FOR_POSTER.md"].read_text(encoding="utf-8"))

    # Values that were wrong or are now out of date must not survive anywhere.
    stale = {
        "448 actives": "the old wrong test-active count",
        "0.854": "the old 3-seed random-split mean",
        "+0.058": "the old random-minus-scaffold gap",
    }
    if abs(mean_auc - 0.785) > 0.0005:
        stale["0.785"] = "the old mean AUC"
    if width != 2055:
        stale["2,055"] = "the old input width"
    if trees != 300:
        stale["300 trees"] = "the old tree count"
    if abs(best.roc_auc - 0.906) > 0.0005:
        stale["SR-MMP (0.906"] = "the old best-assay value"

    # A changelog entry may name an old value to say it was removed. Such a line
    # is history, not a claim, so it is skipped and counted in the detail text.
    history_markers = ("stale", "old value", "replaced", "before this task", "superseded")
    print("\nStale value check:")
    for doc, path in DOCS.items():
        if not path.exists() or doc == "REPORT_FOR_POSTER.md":
            # The poster sheet lists the old values on purpose, in its own column.
            continue
        found: list[str] = []
        history = 0
        for block in path.read_text(encoding="utf-8").split("\n\n"):
            hits = [f"{value} ({why})" for value, why in stale.items() if value in block]
            if not hits:
                continue
            if any(marker in block.lower() for marker in history_markers):
                history += len(hits)
                continue
            found.extend(hits)
        detail = "; ".join(found)
        if history:
            detail = (detail + "; " if detail else "") + f"ignored {history} value(s) named as history"
        check(f"{doc} has no stale values", not found, detail)

    # Per-assay AUCs must appear in the poster sheet.
    poster = DOCS["REPORT_FOR_POSTER.md"]
    if poster.exists():
        text = poster.read_text(encoding="utf-8")
        missing = [f"{row.endpoint} {row.roc_auc:.3f}" for row in primary.itertuples()
                   if f"{row.roc_auc:.3f}" not in text]
        check("REPORT_FOR_POSTER.md lists every per-assay test AUC", not missing, str(missing))

    # Seed conflict guard: one headline number, the other clearly labelled.
    seeds = pd.read_csv(ROOT / "assets" / "results" / "seed_results.csv")
    per_seed = seeds.groupby("seed").test_roc_auc.mean()
    check("seed_results.csv has the 5 comparison seeds",
          set(per_seed.index) == {42, 7, 2024, 13, 99}, str(sorted(per_seed.index)))
    check("seed-42 mean matches the deployed headline",
          abs(per_seed.loc[42] - float(primary.roc_auc.mean())) < 0.0015,
          f"{per_seed.loc[42]:.4f} vs {primary.roc_auc.mean():.4f}")
    check("5-seed comparison mean is 0.796 ± 0.002",
          abs(per_seed.mean() - 0.796) < 0.0005 and abs(per_seed.std(ddof=1) - 0.002) < 0.0005,
          f"{per_seed.mean():.4f} ± {per_seed.std(ddof=1):.4f}")
    for name, needle in (("README.md", "0.796"), ("model_card.md", "0.796"),
                         ("REPORT_FOR_POSTER.md", "0.796")):
        path = DOCS.get(name) or ROOT / name
        bad = [ln for ln in path.read_text(encoding="utf-8").splitlines()
               if needle in ln and not any(k in ln.lower() for k in ("5-seed", "5 seeds", "comparison", "over seeds"))]
        check(f"{name} labels the 0.796 value as a comparison run", not bad, "; ".join(bad)[:160])

    # QR code must point at the live app.
    try:
        import cv2  # optional dependency
        qr = ROOT / "assets" / "qr_public_url.png"
        ok = qr.exists()
        text = ""
        if ok:
            img = cv2.imread(str(qr))
            text, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
        check("assets/qr_public_url.png decodes to the live URL",
              ok and text.strip() == "https://druglens-ai.streamlit.app", f"{qr.exists()} {text!r}")
    except ImportError:
        print("  skip  QR decode (opencv not installed)")

    if FAILURES:
        print(f"\n{len(FAILURES)} number check(s) failed:")
        for failure in FAILURES:
            print(f"  - {failure}")
        raise SystemExit(1)
    print("\nAll number checks passed.")


if __name__ == "__main__":
    main()
