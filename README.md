# DrugLens AI

An AI-powered drug-discovery **web app** built for *Science Beyond Boundaries*.
Analyse a molecule, check its drug-likeness, and screen it against 12 Tox21
assays with models trained on real data.

- **For everyone, no account needed.** Every tool works as a guest.
- **Sign-in is optional.** It exists only to save your work to your own account.
  The code for it is included; it needs Auth0 and Supabase keys in the app's
  secrets, so the public guest copy shows the sign-in button as not set up.
- **Honest.** Predictions are for education and research screening only. Tox21
  measures cell assays, not human safety.

## What is real

| Thing | Source |
|---|---|
| Tox21 data | US Tox21 programme (NIH/EPA/FDA), distributed through MoleculeNet (Wu et al., *Chemical Science* 2018); 7,820 cleaned molecules; local copy `assets/data/tox21_clean.csv.gz` |
| Models | 12 Random Forests (2,222 inputs each), scaffold split 80/10/10, seed 42 |
| Metrics | Measured on the held-out test set; stored in `assets/results/` |
| Chemistry | RDKit, computed live for every molecule |
| Name search | PubChem PUG REST (pubchem.ncbi.nlm.nih.gov), the only outbound call |

Data sources and attribution

- Tox21 assays: US Tox21 programme (NIH, EPA, FDA), distributed through MoleculeNet (Wu et al., *Chemical Science* 2018). MoleculeNet repository MIT-licensed; the assay data are public research data. Local copy: `assets/data/tox21_clean.csv.gz` (cleaned, the only Tox21 file in the repo, used at runtime). Source file: `https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/tox21.csv.gz`
- PubChem: NIH NCBI Public Chemical Database, https://pubchem.ncbi.nlm.nih.gov. Accessed via the public PUG-REST service (pubchem.ncbi.nlm.nih.gov). Data may be used freely, subject to the individual depositors' terms on each record. Used only for name lookups and the coverage audit; no assay labels are taken and nothing is trained on PubChem.
- Reference molecules (7): PubChem PUG REST, fetched live by `scripts/build_examples.py` into `assets/data/examples.json`.
- Coverage reference sample: a fixed list of PubChem CIDs fetched once by `scripts/coverage_audit.py`. It is not in this repo, because the licence on individual PubChem records is not clear enough to redistribute; the measured result is in `assets/results/coverage.json`. No labels.
- Models, metrics, thresholds, calibration, familiarity, coverage, neighbour data and feature importances: produced by this project's `train.py` and `scripts/coverage_audit.py` from the Tox21 data and the PubChem reference sample. No third-party model weights are shipped.

Mean test ROC-AUC **0.794** (range 0.622–0.911; ±0.002 over 5 seeds). Accuracy
0.946, but a model that always says "inactive" already scores **0.939**, so accuracy
is not the useful number. Mean recall is **0.149** at the default 0.5 cut-off and
**pooled recall over all test actives is 0.172**: the models rank actives well but
flag few of them at that line. The threshold chosen on validation lifts mean test F1
from 0.228 to 0.348, which is why the app shows the threshold next to every score.

## What the app shows you about its own limits

- **Calibrated probabilities.** Platt scaling was fitted on the validation split
  and scored once on test (Brier 0.048 → 0.045), so the number is a calibrated
  score, not a raw forest vote.
- **Threshold slider.** Choose any cut-off; precision, recall, F1 and the
  confusion matrix are recomputed from real saved probabilities. The threshold
  chosen on validation (best F1) is shown next to the default 0.5.
- **Familiarity warning.** Tanimoto similarity to the nearest molecule the model
  trained on. Far-away chemistry gets a warning, because a confident score on an
  unknown scaffold is meaningless.
- **Measured coverage.** A PubChem sample compared with the 6,256 training
  molecules is 37.0% familiar, 27.0% somewhat unfamiliar and 36.0% outside the
  model's experience; the median nearest-neighbour similarity is 0.500. The
  **What This Model Knows** page shows these numbers, and a molecule outside
  experience gets greyed labels and an "Unreliable here" badge.
- **Exact Tox21 match.** If your molecule is in Tox21, the app says which split
  it is in, so a measured label is never confused with a prediction.
- **SHAP.** Exact TreeSHAP values for the deployed model on your molecule, with
  the top fingerprint bits highlighted on the real 2D structure.
- **Published comparisons.** Random split versus scaffold split, 5 seeds,
  calibration, and a model comparison; all measured, not estimated.

## Guest mode (the default)

Guests get the app immediately. No login wall, no account, no tracking.

- Small inputs (typed names, SMILES, Lab Tools numbers, choices) are kept in the
  **browser tab's own sessionStorage**, so pages and a refresh do not lose them.
  That data is on the user's device, is wiped when the tab closes, and is never
  sent to us.
- Uploaded CSVs and typed molecules are processed in memory and discarded.
- We set no tracking cookie and run no analytics. Streamlit's own session cookie
  only keeps this tab connected to the server; it carries no molecule and no
  profile.

The sidebar says this on screen, and there is a **Clear all my data** button with
an in-page confirmation step.

## Sign-in and saving (opt-in)

Sign-in uses a **managed identity provider** (Auth0 over OpenID Connect). The
provider hosts the form, sends the verification email, handles password reset and
Google sign-in, and applies its own brute-force protection. **This app never sees
or stores a password**, and there is no account file on the host.

- Streamlit stores the sign-in in a server-managed identity cookie. It survives a
  page refresh and a browser restart, and expires after **30 days** or when you
  sign out.
- If `.streamlit/secrets.toml` has no `[auth]` section, sign-in is switched off.
  The button is disabled, the sidebar says why, and every tool still works.
- Nothing is stored silently. A signed-in user presses **Save my work**, or turns
  on **Auto-save to my account**, which starts **off**.
- Saved items follow the account to any device: open **My Saved Work** to load,
  rename, delete or export them (JSON and CSV).
- What is stored: SMILES, typed labels, comparison lists, batch result rows and
  Lab Tools inputs, in your own rows only. Results are re-computed on load, never
  replayed from a stale cache.
- Signing in is never required to analyse, compare, screen or use Lab Tools.

## Privacy wording (use these exact sentences)

> We store none of your molecules or results unless you log in and save them.
> Molecule names you search go to PubChem, and the host keeps ordinary technical
> server logs, such as IP address and time.

Do not say "we store nothing at all". The host's logs and the optional account
database exist.

## Run it locally

```bash
python -m venv .venv
.venv/Scripts/activate            # Windows;  source .venv/bin/activate on macOS
pip install -r requirements.txt
streamlit run app.py
```

Open <http://127.0.0.1:8501>. Training is already done: `train.py` rebuilt every
model and metric file, and `assets/models/` holds the 12 deployed Random Forests
(compressed with joblib, 67 MB). `requirements-dev.txt` adds XGBoost, LightGBM,
SHAP and Playwright for the comparison and the tests; the deployed app needs
SHAP, which is in `requirements.txt`.

## Deploy it

See **DEPLOY.md**. Short version: push to GitHub, create the app on Streamlit
Community Cloud, branch `main`, file `app.py`, Python 3.14, deploy. The guest
site needs no secrets: sign-in and saving stay off, and every analysis tool
works.

## Demo day without internet

`run_offline.bat` (Windows) starts the local copy. `python
scripts/make_offline_backup.py` builds a zip with the code, the 12 compressed
models, the static files and the pinned requirements — no secrets, no virtual
environment, no uncompressed originals. A demo copy was extracted from that zip
and answered `/_stcore/health` with 200.

Name search needs PubChem, so paste a SMILES string if the network is down.

## Checks

With the app on `127.0.0.1:8501`:

The full check scripts live in the author's local copy, not in this repo, so the
repo holds only what the app opens at runtime. The two main ones:

```bash
python scripts/verify.py       # chemistry, models, lab maths, live pages
python scripts/check_numbers.py # every document matches the result files
```

Both passed on the build reported here.

## Limits (measured, not hidden)

- Tox21 assays are not human safety, dose or metabolism.
- One scaffold split decides the headline; the seed spread is about ±0.002 AUC.
  A random split scores 0.853, which is what leakage would look like.
- The models only know Tox21 chemistry; a far-away scaffold can get a confident
  but meaningless score, which is why the app shows the nearest-neighbour
  similarity and an exact-match check.
- Recall is low (0.149 mean, 0.172 pooled on this split): at 0.5 the models miss
  most actives. ROC-AUC shows the ranking is much better than that, and the
  threshold slider shows what a data-chosen cut-off recovers.
- Calibration improved the Brier score (0.048 → 0.045) but lowered recall at the
  fixed 0.5 cut-off, because Platt scaling shrinks low scores. Both effects are
  measured and both are shown; the cut-off is the user's choice, not a hidden
  default.
- The hosted copy does not serve the `static/` folder, so it uses the system
  fonts and loads 3Dmol.js from its public CDN. The local copy uses the files in
  `static/` and works without the network.

## Files

```
app.py                  the ten pages and the shell
utils/                  chemistry, models, feature sets, plots, UI, auth, saved work
assets/models/          12 compressed Random Forests (about 64 MB)
assets/results/         real metrics, probabilities, calibration, thresholds, importances
assets/data/            tox21_clean.csv.gz (exact Tox21 match) and examples.json
static/                 3Dmol.js, local fonts, icons (used by the local copy only)
db/schema.sql           saved_work table, no public access (unused as a guest site)
```
