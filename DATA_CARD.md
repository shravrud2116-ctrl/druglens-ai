# DATA_CARD — DrugLens AI

What data the model learned from, where it came from, what was removed, and what
was deliberately not used. Every number here is read from
`assets/results/` (see `coverage.json`, `metrics.csv`, `dataset_stats.json` and the
other files written by `train.py`), and from the local data files listed below.

## 1. Dataset used for training

| Item | Value |
| --- | --- |
| Name | Tox21 (MoleculeNet distribution) |
| Source URL | `https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/tox21.csv.gz` |
| Local file in the repo | `assets/data/tox21_clean.csv.gz` (cleaned copy used by the app at runtime) |
| Raw download | `assets/data/tox21.csv.gz`, fetched once by `train.py` from the URL above. It is not shipped in the public repo; `train.py` downloads it again if it is missing. |
| Raw rows | 7,831 |
| Rows removed | 11 (unreadable SMILES); 0 duplicates; 0 rows without any label |
| Usable molecules | 7,820 |
| Distinct Bemis-Murcko scaffolds | 2,322 (1,535 in the training split) |
| Labels | 12 cell-assay endpoints, each `1` active, `0` inactive, or blank (not tested) |
| Label meaning | Activity in that laboratory assay only. Not human toxicity, not dose, not safety |

Per-assay label balance (labelled molecules / actives):

| Assay | Labelled | Actives | Active share |
| --- | --- | --- | --- |
| NR-AR | 7,255 | 307 | 4.2% |
| NR-AR-LBD | 6,748 | 237 | 3.5% |
| NR-AhR | 6,539 | 767 | 11.7% |
| NR-Aromatase | 5,813 | 300 | 5.2% |
| NR-ER | 6,183 | 791 | 12.8% |
| NR-ER-LBD | 6,945 | 349 | 5.0% |
| NR-PPAR-gamma | 6,441 | 186 | 2.9% |
| SR-ARE | 5,824 | 941 | 16.2% |
| SR-ATAD5 | 7,062 | 263 | 3.7% |
| SR-HSE | 6,460 | 372 | 5.8% |
| SR-MMP | 5,803 | 917 | 15.8% |
| SR-p53 | 6,764 | 422 | 6.2% |

## 2. Licence and terms

**Tox21 data.** The assay data come from the US Tox21 programme (NIH, EPA, FDA) and
are distributed publicly through MoleculeNet (Wu et al., *Chemical Science* 2018,
https://doi.org/10.1039/C6SC03377A and the MoleculeNet repository). The assay data
themselves are public research data with no separate standalone licence text on the
distribution. The MoleculeNet repository is MIT-licensed; this project uses the
compressed file (`assets/data/tox21.csv.gz`) and the cleaned copy
(`assets/data/tox21_clean.csv.gz`) for education and research, ships both with the
app, and does not redistribute any other restricted dataset.

**PubChem.** Approximately 2,000 fixed PubChem CIDs were fetched through the public
PUG-REST service (pubchem.ncbi.nlm.nih.gov) to measure coverage. PubChem states that
its data may be used freely, subject to the individual depositors’ terms on each
record. What the app stores from PubChem is only: the CID, the canonical SMILES and
InChIKey it returned for a name search, and a small fixed CID list used once for the
coverage audit. No assay labels are taken from PubChem and nothing is trained on it.

**Reference data files in this repo, and how they are used:**

| File | Source / licence | Used by app at runtime? |
| --- | --- | --- |
| `assets/data/tox21_clean.csv.gz` | Tox21 via MoleculeNet (public research data; MoleculeNet repository MIT). Downloaded from the URL above. | **Yes.** Exact Tox21 match lookup and split lookup. |
| `assets/data/tox21.csv.gz` | Same as above (raw download source). | No. Used by `train.py` only, and not shipped in the public repo. |
| `assets/data/examples.json` | PubChem PUG REST, fetched live by `scripts/build_examples.py` (7 molecules). PubChem terms apply to each record. | **Yes.** Reference molecules for the analyzer and the home page. |
| `assets/data/coverage_reference.csv` | PubChem PUG REST, fixed CID list fetched once by `scripts/coverage_audit.py`. Public data subject to depositor terms on each record. No labels. | No. **Left out of the public repo**: the licence is not clear enough to redistribute. The app does not open it; only `scripts/coverage_audit.py` and `scripts/poster_shots.py` read it. |
| `assets/results/*.json`, `*.csv`, `*.npz` | Produced by `train.py` and `scripts/coverage_audit.py` from the Tox21 data and the PubChem reference sample. No third-party licence; project output. | **Yes.** All metrics, thresholds, calibration, familiarity, neighbour data, coverage and examples metadata. |

If a downstream distributor needs a formal data licence for Tox21 or PubChem, download
the files yourself from the URLs above and review the current terms; this project ships
them as convenience copies of public data.

## 3. Datasets checked and skipped

| Dataset | Why it was considered | Verdict |
| --- | --- | --- |
| ClinTox (MoleculeNet) | Clinical toxicity labels, 1,491 molecules | **Skipped.** Licence terms for redistribution are unclear, and the labels are not Tox21 assays, so mixing them into the 12 columns would be dishonest |
| ToxCast (full) | Hundreds of assays, ~8,600 chemicals | **Skipped for this version.** Public, but assay mapping to these 12 endpoints is not one-to-one; each would have to become a new endpoint with its own card and scores |
| hERG, Ames, DILI benchmarks | Different endpoints that would broaden the app | **Skipped.** No single licence-clear, downloadable, reproducible version was confirmed in the time available |
| ChEMBL | Large unlabelled/labelled chemistry collection | **Skipped.** CC BY-SA 4.0 share-alike would apply to a derived dataset; not adopted without a licence review |
| ZINC sample | Unlabelled chemistry for representation learning | **Skipped.** No representation-learning model could be trained here (see below) |
| ChemBERTa / MolFormer / Chemprop checkpoints | Pretrained representations | **Skipped.** `torch` cannot be installed on this machine's Python 3.14, so none of these can run offline in the deployed app |
| Graph neural network (Chemprop) | Stronger model family | **Skipped.** Same `torch` limit; no GPU |

Because no new labelled dataset was adopted, there is **no merged dataset** and no
cross-dataset leakage risk in this version. The leakage proof therefore covers the
single Tox21 scaffold split: no molecule appears in more than one of train,
validation and test, and whole scaffolds are assigned to one split only
(`dataset_stats.json` → `split`). If a second dataset is added later, the rule is:
standardise (largest fragment, neutralise, canonical SMILES + InChIKey),
de-duplicate, resolve conflicting labels by keeping both assays separate, then
split by scaffold over the merged table.

## 4. Cleaning

1. Read the compressed CSV with pandas.
2. Parse every SMILES with RDKit; drop rows that fail (11).
3. Drop exact duplicate structures (0 here, de-duplicated by canonical SMILES).
4. Drop rows with no label in any of the 12 assays (0).
5. Split by Bemis-Murcko scaffold: 80% train, 10% validation, 10% test, fixed seed
   42; scaffolds never cross splits (6,256 / 782 / 782 molecules).
6. Test labels are used once, at the end, for scoring only. Selection, calibration
   and thresholds use training and validation data only.

## 5. Features

2,222 numbers per molecule: 2,048 Morgan fingerprint bits (radius 2), 167 MACCS
keys, and 7 descriptors (molecular weight, cLogP, TPSA, H-bond donors, H-bond
acceptors, rotatable bonds, ring count). No SMILES text is learned; no pretrained
embedding is used.

## 6. Coverage of real-world chemistry

From `assets/results/coverage.json`:

- Reference collection: fixed PubChem sample, 1,996 readable molecules, compared
  with the 6,256 training molecules.
- Similarity-only bands: familiar 37.5%, somewhat unfamiliar 27.4%, outside
  experience 35.1%. With structural guards: 37.0% / 27.0% / 36.0%.
- Guard thresholds: 4 heavy atoms / 5 fingerprint bits (1st percentile of the
  training molecules), plus a metal atom and a salt or mixture.
- Median highest Tanimoto similarity: 0.500.
- 141 hard molecules probed, 136 readable. With guards, 19 of 19 readable metal
  compounds and 18 of 19 salts are outside experience; 17 of 20 very small
  molecules are outside; peptides and large natural products are mostly inside
  because Tox21 itself contains such molecules.
- When a molecule is outside experience the app greys the risk labels and says
  "Unreliable here".
- Source of the reference sample: a fixed list of PubChem CIDs fetched once through
  the public PUG-REST service and recorded in `assets/data/coverage_reference.csv`.

## 7. Known gaps

- Tox21 covers a narrow slice of chemistry: 7,820 molecules, mostly small organic
  compounds tested in 12 cell assays.
- No human safety, dose, metabolism or organ-level toxicity data is present.
- No metals, salts, polymers or mixtures were trained on in a meaningful number.
- The model has never seen the molecules you type, unless the app says it has.

## 8. Attribution

- Tox21 assay data: US Tox21 programme (NIH, EPA, FDA), distributed through
  MoleculeNet (Wu et al., *Chemical Science* 2018). Public research data; the
  MoleculeNet repository is MIT-licensed.
- Tox21 file: `https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/tox21.csv.gz`
- PubChem: NIH National Center for Biotechnology Information, Public Chemical
  Database, https://pubchem.ncbi.nlm.nih.gov. Accessed via the public PUG-REST
  service (pubchem.ncbi.nlm.nih.gov). Data may be used freely subject to depositor
  terms on individual records.
- Models, metrics, thresholds, calibration, familiarity, coverage, neighbour data
  and feature importances: produced by this project's `train.py` and
  `scripts/coverage_audit.py` from the data above. No third-party model weights are
  shipped.

Educational and research screening only. Not medical advice.
