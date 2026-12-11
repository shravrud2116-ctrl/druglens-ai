# REPORT_FOR_POSTER

Every value below is read from `assets/results/` (this run) or `assets/results_previous/` (the run before this task). Nothing is typed in by hand.

## 0. TEAM AND LIVE SITE

| Item | Value |
| --- | --- |
| Team name | Team TriLens |
| Members | Rudra Kanase, Shravani Landge and Kirtika Bhagat |
| Live site | https://druglens-ai.streamlit.app |

Alternative team names considered: Team MoleculeLab, Team ToxLens.

## A. HEADLINE NUMBERS

| Item | New value | Old value (before this task) | Source file |
| --- | --- | --- | --- |
| Usable molecules | 7,820 | 7,820 | dataset_stats.json |
| Raw rows | 7,831 | 7,831 | dataset_stats.json |
| Removed rows | 11 (11 unreadable SMILES, 0 duplicates, 0 with no label) | same | dataset_stats.json |
| Assays | 12 | 12 | dataset_stats.json |
| Features per molecule | 2,222 (2,215 fingerprint bits + 7 descriptors) | 2,055 | feature_config.json |
| Split sizes train / validation / test | 6,256 / 782 / 782 | same | dataset_stats.json |
| Split method | scaffold split (Bemis-Murcko scaffolds grouped, largest groups to train) | same | dataset_stats.json |
| Models in the app | 12 (one per assay), family: Random Forest | 12 Random Forests | training_summary.json |
| Trees and key settings | 300 trees, max_features=sqrt, min_samples_leaf=1, class_weight=balanced | 300 trees | feature_config.json |
| Mean test ROC-AUC (deployed models, seed 42) | 0.794 | 0.785 | metrics.csv |
| 5-seed comparison run, mean ± SD | 0.796 ± 0.002 (seeds 42, 7, 2024, 13, 99) | — | seed_results.csv, split_comparison.json |
| Mean validation ROC-AUC | 0.822 | 0.819 | training_summary.json |
| Median per-assay test AUC | 0.811 | 0.795 | metrics.csv |
| Range of per-assay test AUC | 0.622 – 0.911 | 0.628 – 0.906 | metrics.csv |
| Mean test accuracy | 0.946 | 0.946 | metrics.csv |
| Mean test precision | 0.694 | 0.646 | metrics.csv |
| Mean test recall (mean of 12) | 0.149 | 0.221 | metrics.csv |
| Pooled recall (all test actives) | 0.172 | 0.248 | training_summary.json |
| Mean test F1 | 0.228 | 0.321 | metrics.csv |
| Always-inactive accuracy (mean) | 93.9% | 93.9% | metrics.csv |
| Always-inactive accuracy (range) | 85.2% – 98.0% | 85.2% – 98.0% | metrics.csv |
| Total test-set actives | 464 | 464 | metrics.csv |

### Model comparison (mean test ROC-AUC)

| Model family | Mean test ROC-AUC | Role |
| --- | --- | --- |
| Random Forest | 0.794 | **USED FOR PREDICTIONS** |
| Extra Trees | 0.788 | comparison only |
| XGBoost | 0.777 | comparison only |
| LightGBM | 0.772 | comparison only |
| Logistic Regression | 0.652 | comparison only |

- Random split mean ROC-AUC: 0.853 (5 seeds)
- Scaffold split mean ROC-AUC: 0.796 (5 seeds)
- Gap (random minus scaffold): +0.057
- Calibration adopted: **True**; mean Brier 0.0484 before, 0.0449 after Platt, 0.0456 after isotonic
- Threshold chosen on validation (max F1): mean test F1 0.348 against 0.228 at the default 0.5
- Training time of the final run: 697.4 s
- Total experiment time (all cross-validation fits): 2347 s
- Deployed model files: 67.0 MB
- Example molecules shipped in the app: 7 reference molecules from PubChem (assets/data/examples.json)

#### Coverage of real chemistry (from assets/results/coverage.json)

- Distinct scaffolds in Tox21: 2,322 (1,535 in the training split)
- PubChem reference set: 1,996 readable molecules of 2,000 requested, compared with 6,256 training molecules using the model's own fingerprint
- Median highest Tanimoto: 0.500
- Bands with structural guards: familiar 37.0%, somewhat unfamiliar 27.0%, outside experience 36.0%
- Similarity-only bands: familiar 37.5%, somewhat unfamiliar 27.4%, outside experience 35.1%
- Guard thresholds: 4 heavy atoms / 5 fingerprint bits (1st percentile over the real training molecules)
- Edge molecules probed: 141, 136 readable by RDKit; metals and salts are mostly reported as outside experience

- PubChem reference source: PubChem PUG-REST (ConnectivitySMILES, InChIKey) (https://pubchem.ncbi.nlm.nih.gov/rest/pug/)
- PubChem reference licence: PubChem data is free to use (see the PubChem download policy).
- PubChem reference fetched: 2026-12-10; sampling rule: CIDs 1 to 600000 in steps of 100, first 2000 that exist, in CID order

## B. PER-ASSAY TABLE

Bar height rule: 1 cm = 0.1 AUC, so height in cm = AUC × 10, to 1 decimal.

| Assay | Test ROC-AUC | ± SD over seeds | OLD test ROC-AUC | Accuracy | Precision | Recall | F1 | Test molecules | Test actives | Always-inactive accuracy | Bar height (cm) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NR-AR | 0.653 | 0.012 | 0.661 | 0.970 | 0.000 | 0.000 | 0.000 | 731 | 22 | 97.0% | 6.5 |
| NR-AR-LBD | 0.673 | 0.018 | 0.685 | 0.983 | 0.750 | 0.214 | 0.333 | 688 | 14 | 98.0% | 6.7 |
| NR-AhR | 0.904 | 0.005 | 0.903 | 0.940 | 0.938 | 0.278 | 0.429 | 664 | 54 | 91.9% | 9.0 |
| NR-Aromatase | 0.861 | 0.004 | 0.840 | 0.962 | 1.000 | 0.080 | 0.148 | 610 | 25 | 95.9% | 8.6 |
| NR-ER | 0.622 | 0.008 | 0.628 | 0.902 | 0.250 | 0.016 | 0.031 | 640 | 61 | 90.5% | 6.2 |
| NR-ER-LBD | 0.734 | 0.011 | 0.738 | 0.961 | 1.000 | 0.034 | 0.067 | 711 | 29 | 95.9% | 7.3 |
| NR-PPAR-gamma | 0.801 | 0.006 | 0.784 | 0.973 | 0.714 | 0.238 | 0.357 | 660 | 21 | 96.8% | 8.0 |
| SR-ARE | 0.800 | 0.003 | 0.800 | 0.877 | 0.750 | 0.247 | 0.372 | 575 | 85 | 85.2% | 8.0 |
| SR-ATAD5 | 0.880 | 0.008 | 0.832 | 0.972 | 1.000 | 0.048 | 0.091 | 714 | 21 | 97.1% | 8.8 |
| SR-HSE | 0.821 | 0.003 | 0.789 | 0.945 | 0.700 | 0.175 | 0.280 | 649 | 40 | 93.8% | 8.2 |
| SR-MMP | 0.911 | 0.002 | 0.906 | 0.925 | 0.724 | 0.368 | 0.488 | 588 | 57 | 90.3% | 9.1 |
| SR-p53 | 0.874 | 0.004 | 0.850 | 0.949 | 0.500 | 0.086 | 0.146 | 686 | 35 | 94.9% | 8.7 |

- Best assay: **SR-MMP (0.911)**; old best was SR-MMP (0.906). Unchanged.
- Weakest assay: **NR-ER (0.622)**; old weakest was NR-ER (0.628). Unchanged.
- Assays where accuracy is below always-inactive accuracy: **NR-ER** (90.2% vs 90.5%).

## C. SENTENCES FOR THE POSTER

1. “The model ranks a real active above a real inactive about **79 times in 100**.” Computed as mean test ROC-AUC 0.794 × 100. TRUE for the final models.
2. “It finds about **1 in 7** of the real actives.” Computed from the mean of the 12 per-assay recalls (0.149). TRUE as a mean; per assay the best is 1 in 3 (SR-MMP, recall 0.368) and the worst is 1 in 61 (NR-ER, 0.016). NR-AR flags no active at 0.5.
   Pooled version: “about **1 in 6** of all test actives together” (pooled recall 0.172). TRUE.
3. “Always saying inactive scores about **93.9%** accuracy.” Computed from the real test labels; per assay it ranges 85.2%–98.0%. TRUE.
4. “A random split would score **0.853** versus **0.796** for the scaffold split (5-seed comparison run).” Measured, gap +0.057. TRUE as measured.

## D. FEATURE STATUS

| Feature | Status | Evidence | Where to see it |
| --- | --- | --- | --- |
| Threshold slider | DONE | Live precision/recall/F1/confusion from saved probabilities; validation-chosen threshold scored on test | AI Toxicity Prediction → “Where should the line be drawn?”; Model Performance → Threshold tab |
| Familiarity (nearest-neighbour) warning | DONE | Tanimoto to the nearest training molecule per assay; cut-offs 0.41/0.57 from validation terciles | AI Toxicity Prediction → “Is this molecule familiar to the model?” |
| SHAP explanation | DONE | Exact TreeSHAP values for the deployed model, top fingerprint bits highlighted on the real structure | AI Toxicity Prediction → “SHAP values for this model on this molecule” |
| Probability calibration | DONE (tested; adopted=True) | Platt and isotonic fitted on validation, scored once on test; Brier 0.0484 → 0.0449 | Model Performance → Calibration tab |
| Corrected substructure drawing | DONE | Atoms highlighted on the real 2D molecule; radius-0 bits labelled “one carbon atom” etc., never CH4/H2O/NH3 | AI Toxicity Prediction → Explanation |
| Gentle 3D zoom with + / − / Reset | DONE | 4% per wheel notch, clamped 0.55×–2.20×, 44 px buttons; measured in Chromium | Molecule Analyzer → 3D structure |
| Random-vs-scaffold comparison | DONE | 0.853 vs 0.796 | Model Performance → Seeds & splits tab |
| Multi-seed results | DONE | 5 seeds, mean ± SD per assay | Model Performance → Seeds & splits tab |
| Retrained models | ADOPTED | validation 0.822 vs 0.819; test 0.794 vs 0.785 | Model Performance → Experiments tab |

Claims the app makes that are not tested:

- The installed PWA icon needs the network. Tested only as a local server, not on a real phone.
- This copy is guest only: there is no sign-in and no saved work. `utils/auth.py` and `utils/account.py` remain in the repository for reference but nothing calls them, so there is no login to test.
- The 3D viewer touch pinch was tested with synthetic TouchEvents in Chromium, not a real finger.
- Community Cloud memory use is not tested; only this laptop was measured.

## E. POSTER CLAIM CHECK

| # | Claim | Verdict | Evidence / corrected wording |
| --- | --- | --- | --- |
| 1 | “7,820 molecules” | TRUE | 7,820 usable molecules in dataset_stats.json |
| 2 | “2,055 numbers each” | TRUE WITH CHANGE | Now 2,222 numbers: 2,215 fingerprint bits + 7 descriptors |
| 3 | “6,256 / 782 / 782 by scaffold” | TRUE | dataset_stats.json split block |
| 4 | “Random Forest, 300 trees” | TRUE | Random Forest, 300 trees |
| 5 | “12 probabilities” | TRUE | One probability per assay on the prediction page |
| 6 | “12 assays” | TRUE | ENDPOINTS list and metrics.csv |
| 7 | “0.785 mean ROC-AUC” | TRUE WITH CHANGE | Now 0.794 |
| 8 | “Random Forest 0.785, XGBoost 0.766, Logistic Regression 0.614” | TRUE WITH CHANGE | Random Forest 0.794; Extra Trees 0.788; XGBoost 0.777; LightGBM 0.772; Logistic Regression 0.652 |
| 9 | “mean recall 0.221” | TRUE WITH CHANGE | Now 0.149 (pooled 0.172) |
| 10 | “Shows its error rates” | TRUE | Model Performance → Metrics tab: ROC-AUC, accuracy, always-inactive accuracy, precision, recall, F1 per assay; Threshold tab adds the confusion matrix |
| 11 | “Tested on unseen scaffolds” | TRUE | Scaffold split; test has 375 scaffolds that never appear in training |
| 12 | “Works on phone and laptop” | TRUE WITH CHANGE | Tested in Chromium at 1440 px and 390 px (browser emulation). No physical phone was used. Say “tested in a browser at phone width” |
| 13 | “Next: threshold slider, familiarity warning, SHAP” | TRUE WITH CHANGE | All three are now done; move them from “next” to “done” |
| 14 | Tools line “RDKit, PubChem, scikit-learn, XGBoost, Streamlit” | TRUE WITH CHANGE | Add LightGBM (comparison) and shap (per-molecule explanation); Extra Trees is also compared |
| 15 | “Cell-assay data, not human safety. Not medical advice.” | TRUE | Stated on the prediction page, Methodology page and footer |

- “No login” is TRUE, and stronger now: the live site is guest only. There is no sign-in button, no account and no saved-work page. Every tool works for every visitor.
- “No data stored” is TRUE with one wording change. Correct wording: “We store none of your molecules or results. Molecule names you search go to PubChem, and the host keeps ordinary technical server logs, such as IP address and time.” Do not say “nothing at all leaves the device”.
- “No accounts” is TRUE for this copy. `utils/auth.py` and `utils/account.py` stay in the repository for reference, but nothing calls them and the app shows no login control.

## F. BEST SCREENSHOTS

| Frame | File | Molecule | In the Tox21 training set? |
| --- | --- | --- | --- |
| Molecule Analyzer, 2D + 3D | screenshots/poster/1-analyzer.png | Sildenafil (PubChem CID 135398744) | no — this exact molecule is not in Tox21 |
| AI Toxicity Prediction, 12 bars | screenshots/poster/2-prediction.png | Sildenafil (PubChem CID 135398744) | no — this exact molecule is not in Tox21 |
| Model Performance | screenshots/poster/3-performance.png | — (metrics page) | — |

Light theme, 1440 px desktop width, captured from the running app by `scripts/poster_shots.py`.

Absence from the training data was checked by canonical SMILES and InChIKey against assets/data/tox21_clean.csv.gz and assets/data/coverage_reference.csv; the result is stored in screenshots/poster/info.json.

The screenshots show the tool working on a real molecule. They are not a measure of accuracy, and the molecule is not a Tox21 test case.

Note: this molecule is not in the Tox21 table, so the screenshots show a real structure that was never in the training data. The app reports it as **familiar** (nearest training neighbour Tanimoto 0.82); that is a similarity statement, not a measured label, and the page says so.

## G. SPOKEN-SCRIPT NUMBERS

- “about **7,820 molecules**”
- “mean score **0.794**”
- “ranks the active higher about **79 times out of 100**”
- “finds only about **1 in 7**” (pooled: 1 in 6)
- “always saying inactive is right about **93.9%** of the time”
- best assay: **SR-MMP, 0.911**
- weakest assay: **NR-ER, 0.622**

## H. THINGS A JUDGE MAY CATCH

1. The headline is one scaffold split. The seed spread is ±0.002 AUC, so quote it.
2. Mean recall is low (0.149); pooled recall is 0.172. Say which one you mean.
3. Accuracy (0.946) is close to always-inactive accuracy (93.9%). Do not present accuracy as skill.
4. Calibration was tested and adopted (mean Brier 0.0484 → 0.0449). The numbers shown are Platt-calibrated, and at the fixed 0.5 cut-off this lowers recall, which is why the threshold slider matters. Say “calibrated”, not “tree-vote share”.
5. The random-split score (0.853) is +0.057 above the scaffold score. A judge may ask why you did not report the higher one.
6. Tox21 is cell-assay data. It is not human safety, dose or metabolism.
7. The app is a PWA, not a native app, and it is not in an app store.
8. The live site is guest only: no sign-in, no account, no saved work. Do not claim a login feature.
9. The 3D viewer pinch was tested with synthetic touch events, not a physical phone.
10. The model learned from Tox21 only; about 36% of a real PubChem sample has no close training neighbour. Do not present its scores as applying to any molecule.
11. No new dataset was adopted because no licence-clear option was available in the time available; the experiment table is kept as that evidence.
12. SHAP explains the model, not the biology: a high contribution is not proof of cause.
    At 0.5, NR-AR flags no active at all after calibration. Raise the threshold on that assay, or quote its ROC-AUC instead of its recall.

13. The deployed model uses 2,222 inputs; any older text that says 2,055 is out of date.

14. The best assay is SR-MMP (0.911); the weakest is NR-ER (0.622). Check any slide that says otherwise.

15. Questions the evidence cannot answer: will this molecule harm a person? what dose? does it affect metabolism? is it safe in animals? None of these can be answered by this model.

