# DRUGLENS AI — GLOSSARY

Plain-English meanings for every technical word the app, the guide and the poster
use. The numbers quoted here come from `assets/results/` (see `coverage.json`,
`metrics.csv`, `training_summary.json`, `calibration.json`, `thresholds.json`,
`split_comparison.json`).

## About the data

**Tox21.** A public set of 12 laboratory cell assays run by the US Tox21
programme (NIH, EPA, FDA). This project uses 7,820 cleaned molecules from it.

**Assay.** One laboratory test. "Active" means the molecule did something in that
test; "inactive" means it did not. It is not a statement about people.

**Label.** The measured answer for one molecule in one assay: 1 (active),
0 (inactive), or blank (not tested).

**Scaffold.** The core ring-and-linker skeleton of a molecule, with the outer
groups removed (Bemis-Murcko scaffold). Tox21's 7,820 molecules share 2,322
scaffolds.

**Scaffold split.** The train / validation / test split keeps all molecules with
the same scaffold together, so the test set asks about new chemistry. This is the
honest split, and it gives the headline number.

**Random split.** Rows are split at random, so near-identical molecules can land
in both training and test. It scores higher because of that shortcut: 0.853
against 0.796 for the scaffold split (5 seeds each).

## About the features

**Morgan fingerprint.** A list of 2,048 yes/no bits describing small
neighbourhoods of atoms (radius 2). A bit is "on" if that fragment is present.

**MACCS keys.** 167 fixed chemical-question bits, such as "is there a carbonyl
group?".

**Fingerprint bit / on-bit.** One entry in that list. "On-bits" means the number
of bits set to 1; very small molecules set only a few.

**Descriptor.** A single computed number, such as molecular weight or LogP. This
project adds 7 of them.

**Feature width.** The number of inputs per molecule: 2,222 here (2,215
fingerprint bits + 7 descriptors).

## About the scores

**Probability.** The model's number between 0 and 1 for one assay. It is
calibrated (see *Platt scaling*), not a guarantee.

**ROC-AUC.** The chance that a real active gets a higher score than a real
inactive. 0.5 is a coin flip, 1.0 is perfect. Mean test value: 0.794.

**Accuracy.** The share of all molecules classified correctly. It misleads here,
because 93.9% of test molecules are inactive.

**Always-inactive accuracy.** What accuracy a model gets by answering "inactive"
every time: 93.9% here. Any accuracy close to this has learned little.

**Precision.** Of the molecules flagged active, the share that really are active.

**Recall.** Of the real actives, the share the model flags. Mean 0.149 at the 0.5
cut-off: about 1 active in 7.

**Pooled recall.** Recall computed over all test actives at once, not averaged
per assay: 0.172 here.

**F1.** One number that balances precision and recall.

**Threshold / cut-off.** The probability above which a molecule is called active.
The default is 0.5; the app also shows the per-assay cut-off chosen on validation
data, which lifts mean test F1 from 0.228 to 0.348.

**Calibration.** Whether a score of 0.3 really means "active about 30% of the
time".

**Brier score.** Average squared error of the probabilities; lower is better.
0.0484 before calibration, 0.0449 after Platt scaling on the test split.

**Platt scaling.** A one-parameter rescaling fitted on validation data and scored
once on test. It is what makes the displayed numbers calibrated.

**Seed.** The random number that fixes a run. Five seeds (42, 7, 2024, 13, 99)
show how much a score moves by chance: ±0.002 AUC for the scaffold split.

## About the limits

**Applicability domain.** The chemistry a model can reasonably speak about. It
has no sharp edge, which is why the app measures it instead of asserting it.

**Tanimoto similarity.** A 0-to-1 measure of how much two molecules share
fingerprint bits. 1.0 means identical fingerprints. The median for a real PubChem
sample against the 6,256 training molecules is 0.500.

**Familiarity band.** A label from that similarity: familiar (37.0% of a
1,996-molecule PubChem sample), somewhat unfamiliar (27.0%), outside experience
(36.0%). Similarity alone, without the guards, gives 37.5% / 27.4% / 35.1%.

**Guard.** A structural rule that can only move a molecule to "outside
experience": a metal atom, a salt or mixture, or fewer than 4 heavy atoms / 5 fingerprint bits (the 1st percentile of the training molecules).

**Heavy atom.** Any atom that is not hydrogen.

**"Unreliable here".** The badge the app shows when a molecule is outside
experience. The risk labels are greyed at the same time, so no confident red or
green appears.

**SHAP / TreeSHAP.** A method that splits one prediction into per-feature
contributions. It explains the model, not the biology, and a large contribution
is not proof of cause.

## About the software

**PWA (installable web app).** A website that can be added to a phone home
screen. It is not a native app and is not in an app store; every page still needs
the network, because the server renders it.

**OIDC (OpenID Connect).** The sign-in standard used here. The identity provider
hosts the form and the password; this app receives only a token.

**RLS (row-level security).** A Postgres rule that makes the database itself
refuse to return another user's rows, even if the app asks for them.

**Session storage.** A browser store that belongs to one tab and is cleared when
the tab closes. Guest inputs live here and are never sent to the host.

**Supabase / Postgres.** Not used in this guest-only build. An earlier design
used a hosted database for signed-in saved work; the current app has no login
and keeps no guest work on a server.

## Three sentences that must never be said

1. "This tells you whether the molecule is safe for people." It does not. Tox21
   is cell-assay data, not human safety, dose or metabolism.
2. "The model is confident, so the answer is right." Confidence on unfamiliar
   chemistry means nothing; check the familiarity band first.
3. "It works on any molecule." About 36% of a real PubChem sample has no close
   training neighbour, and the app greys those results.

Educational and research screening only. Not medical advice.
