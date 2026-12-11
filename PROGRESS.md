# DrugLens AI — progress log

## Large screen mode, team names, real-molecule hero, easy guide (11 December 2026)

Goal: a guest-only site that is easier to show to other people, names the team,
and explains itself to a reader with no chemistry.

- **"Presentation mode" renamed "Large screen mode"** in the sidebar, its
  tooltip, the guide, the glossary and the tests. It is ON for every new
  visitor. A visitor can switch it off; the choice is written to the tab's own
  `sessionStorage` and survives page changes and a refresh in that tab.
- **The browser bridge was rebuilt.** The old `components.html` handshake never
  returned a value, so saved page/theme/display choices were never restored. A
  small local component (`static/persist_component/`) now speaks Streamlit's
  component protocol correctly (`args` is an object in Streamlit 1.68) and reads
  and writes one sessionStorage entry. No new dependency and no server storage.
  An explicit link (`?page=...`, `?theme=...`) now wins over the tab memory.
- **Guest privacy line restored in the sidebar** without any account block:
  "We store none of your molecules or results" (README wording).
- **Team names in one place:** `utils/branding.py` holds `Team TriLens` and the
  three members. They appear on the Home hero, the footer of every page, the
  Methodology & About page, the easy guide cover and the README.
- **New Home hero:** a canvas animation with four real PubChem reference
  molecules drawn from RDKit 2D coordinates (`utils/molecule_shapes.py`), a
  slowly rotating DNA double helix, drifting hexagon rings and a soft glow. No
  CDN, no new file over a few KB, `pointer-events: none`, about 40 fps cap,
  pauses when the tab is hidden, and draws one calm frame under
  `prefers-reduced-motion`. Measured locally at about 31 fps with 4 sprites.
- **`docs/DrugLens_AI_Easy_Guide.pdf`** (14 pages) for a first-year student:
  the project, one molecule's journey, the five model families with real test
  ROC-AUC, the inputs, every page, a 48-term A-to-Z glossary, the per-assay
  results, honest limits and judge questions. Built from `assets/results/` by
  `scripts/build_easy_guide.py`; `check_numbers.py` now checks its numbers too.
- **Poster report refreshed** from the result files, with the team, the live URL,
  the bar-height table and TRUE / FALSE / TRUE WITH CHANGE checks.
- **Checks:** `verify.py` 58 PASS; `check_numbers.py` PASS (now includes the easy
  guide and the team names); `test_web.py` rewritten for the guest-only site and
  extended (pages, mode default and persistence, team, hero animation, analyzer
  edge inputs, prediction bars, compare, batch, performance tabs, phone layout).
- **Not tested:** a physical phone (Chromium viewport only), and the live site
  was not redeployed from this machine.

## Final checks, poster molecule, docs rebuilt (10 December 2026)

Goal: run every check against the final app, use a molecule the model has never
seen for the poster, and rebuild the documents from the final numbers.

- **Poster report cleaned.** `scripts/make_poster_report.py` no longer prints
debug lines and writes one PubChem reference block (the duplicate block and the
out-of-place second copy are gone). Re-ran it: 185 lines, every value read from
`assets/results/`.
- **`scripts/check_numbers.py` extended**, then run: coverage numbers (37.0% /
  27.0% / 36.0% with guards, 37.5% / 27.4% / 35.1% similarity-only, median 0.500,
  1,996 PubChem molecules against 6,256 training, 4 heavy atoms / 5 bits) and a
  new per-assay test-active check that the 12 counts match `metrics.csv` and sum
  to 464. Stale-value scan now reads paragraph by paragraph and names how many
  old values it skipped as history. All checks pass.
- **`scripts/verify.py`: 58 checks, all PASS.** **`scripts/test_web.py`: 15
  checks, 0 failures.** Two real fixes were needed, not test edits:
  - the privacy sentence was hidden inside a collapsed expander in the sidebar;
    it now shows in the open for guests (`utils/saving.py`);
  - the menu grew to 10 pages when "What This Model Knows" was added, so the
    test now checks 10 pages and that the new page is in the menu.
- **`scripts/screenshots.py`: 100 page renders** (10 pages x light/dark x
  desktop/phone, plus three responsive widths), 40 screenshots and 4 contact
  sheets. No horizontal overflow, no clipped cards. 40 renders flag small
  Streamlit-internal controls (multiselect tags, uploader icon, iframe open
  button); nothing this project draws.
- **Poster molecule: Sildenafil** (PubChem CID 135398744, C22H30N6O4S). Checked by
  canonical SMILES and InChIKey against all 7,820 molecules of
  `assets/data/tox21_clean.csv.gz` and all 2,000 rows of
  `assets/data/coverage_reference.csv`: it is in neither. The app reports it as
  familiar (nearest training neighbour Tanimoto 0.82) and says it is not in
  Tox21. Three poster screenshots in `screenshots/poster/`, evidence in
  `screenshots/poster/info.json`.
- **Docs rebuilt from the final numbers:** guide PDF (`docs/guide.html` +
  `docs/DrugLens_AI_Project_Guide.pdf`, now describing 10 pages, including the
  coverage page, and the real test counts), new `docs/GLOSSARY.md`, README (10
  pages, coverage bullet), model_card and DATA_CARD (median Tanimoto 0.500, guard
  thresholds stated), PROGRESS (this entry), REPORT_FOR_POSTER.md.
- **Still blocked:** no Auth0 tenant, no Supabase project, no
  `.streamlit/secrets.toml` `[auth]` / `[auth.auth0]` / `[supabase]` block. Real
  sign-in, saving, RLS, cross-device, delete-account and restart-safety tests
  remain untested until those exist. Guests keep every tool either way.

## Report fixes, secure sign-in, honest coverage (10 December 2026)

Goal: fix the report problems, replace the local account file with managed
sign-in, measure what chemistry the model really covers, and refresh every
screenshot and document once from final numbers. Nothing faked.

- **Random split re-run with the same 5 seeds as the scaffold split.**
  Random split now uses all 5 seeds (42, 7, 2024, 13, 99): mean test ROC-AUC
  **0.8528 ± 0.0155**; scaffold mean stays **0.7961 ± 0.0020**; gap **+0.0567**.
  Old value (3 seeds, 0.854 / +0.058) replaced everywhere.
- **Stale numbers removed.** 0.785, 0.766, 0.614, 0.906, 0.221, 0.628, 448,
  "1 in 5", "one split, one seed", "tree-vote share", "no data stored",
  "2,055 features" updated to the real current values in app.py, README.md,
  model_card.md, PROGRESS.md, DEPLOY.md, docs/guide.html and DATA_CARD.md.
- **Sign-in replaced.** Local `db/accounts.json` and username/password form
  removed. Sign-in now uses Auth0 over OpenID Connect through
  `utils/auth.py`; `utils/account.py` talks to a Supabase Postgres table with
  row-level security; `utils/saving.py` holds the guest privacy and consent
  wording. No password or credential leaves the host. No account file on the host.
- **Coverage measured.** `scripts/coverage_audit.py` ran against 2,000 PubChem
  CIDs; 1,996 readable; guard thresholds 4 heavy atoms and 5 fingerprint bits
  from the training 1st percentile. Bands (with guards): familiar 37.0%,
  somewhat unfamiliar 27.0%, outside experience 36.0%. 141 edge molecules
  probed, 136 readable. Wrote `assets/results/coverage.json` and
  `assets/data/coverage_reference.csv`.
- **New page.** "What This Model Knows" added in app.py, built only from
  coverage.json. Molecules outside experience grey their risk labels and say
  "Unreliable here" instead of a confident red or green label.
- **Model Performance page** shows a "Flagged active" column and the note that
  precision and recall are unstable when only a few molecules are flagged;
  ROC-AUC is the fairer summary.
- **Coverage audit was honest and did not help via new data.** ClinTox/ToxCast
  and other labelled datasets were checked and skipped (licence or mapping
  unclear); no torch on Python 3.14, so no GNN or pretrained-embedding model
  could run. The current 12 Tox21 Random Forests are kept and the experiment
  table is kept as evidence.

## Username and password login (10 December 2026)

- `utils/auth.py` now holds local accounts instead of Google OIDC. `db/accounts.json`
  keeps a random salt and a PBKDF2-SHA256 hash (200,000 rounds) per user; the
  password is never stored, and the check uses `hmac.compare_digest`.
- The sidebar **Account** block shows a Username field, a Password field and two
  buttons, **Log in** and **Create account**. **My Saved Work** shows the same form
  to a guest. No page is behind the form: guests still use every tool.
- Log out clears the session user and the auto-save marks. The guest privacy note
  now hides when someone is signed in.
- `scripts/test_login_button.py` rewritten: it creates a test account, signs in,
  signs out, refuses a wrong password, signs in again, and deletes its own test
  account. `db/accounts.json` is gitignored.
- Not demonstrated: saving to a cloud database (still no Supabase project), and
  accounts surviving a restart on Community Cloud, where the file system is
  temporary. DEPLOY.md says so.

## Honesty pass and retrain (10 December 2026)

Goal: fix what was wrong or unmeasured, add features that show each prediction's
limits, and retrain with a pre-registered search. Nothing faked; every number
comes from a run on this machine.

### Phase 1 — 3D zoom
- Wheel and trackpad zoom intercepted before 3Dmol.js sees it: 4% per notch,
  clamped 0.55×–2.20×, with + / − / Reset buttons (44 px targets) and damped
  pinch. The page scrolls normally outside the viewer; pause/resume kept.
- `scripts/test_zoom.py` measured 1.040× (1 notch), 1.217× (5), 2.191× (20,
  clamped), 0.550× (40 out), 1.414× (pinch), 390 px 1.040×, no console errors.
- Honest limit: the pinch test uses synthetic `TouchEvent`s in Chromium. No
  physical touch screen was used.

### Phase 2 — correct explanations
- Fragments now highlight atoms on the real 2D structure. No hydrogen-filled
  SMILES, no CH4/H2O/NH3 labels; radius-0 bits say "one carbon atom".
- The old best-assay mismatch (app versus guide) came from `train.py` taking the
  best score over all families: XGBoost scored slightly higher than Random
  Forest on SR-MMP. The app now reports the deployed family only.
- `scripts/test_transitions.py`: 20 quick page switches, 0 leftover elements,
  opacity 1. Cause was a container-wide fade animation, now removed.
- PubChem reference molecules counted from the data: 7. "Runs on one laptop" is
  now "runs on one laptop or a public web host (no cloud server needed)".

### Phase 3 — show the limits
- Nearest-neighbour Tanimoto familiarity per assay, with cut-offs from validation
  terciles (not guessed), an exact Tox21 lookup that says which split the
  molecule is in, an always-inactive accuracy column, and recall both as the
  mean of 12 assays and pooled over all actives.

### Phase 4 — threshold slider
- Both the prediction page and Model Performance use the saved test
  probabilities. The threshold chosen on validation (max F1) is shown next to
  the default 0.5, with live precision, recall, F1 and the confusion matrix.

### Phase 5 — honest comparisons
- Random split vs scaffold split, 5 seeds, Platt and isotonic calibration fitted
  on validation and scored once on test, and exact TreeSHAP.

### Phase 6 — retrain (pre-registered)
- `experiments/plan.md` fixed the search and the adoption rule before any fit:
  highest mean 3-fold scaffold-grouped CV ROC-AUC picks the feature set and the
  model; adopt only if mean validation and test ROC-AUC do not fall and no assay
  drops more than 0.02.
- 612 cross-validation fits (2,347 s of fit time) over 7 feature sets and 10
  model settings, all 12 assays, 7,820 molecules, same 80/10/10 scaffold split. Every row kept in
  `experiments/log.csv`; the pre-retrain results are in
  `assets/results_previous/`.
- Chosen: `morgan2_maccs_desc` (2,222 inputs) with a 300-tree Random Forest.
- Result: validation 0.8221 vs 0.8193, test 0.7944 vs 0.7848, biggest per-assay
  test drop 0.0125 → **adopted**.
- Calibration improved the mean Brier score 0.0484 → 0.0449 with no assay worse
  by more than 0.01, so **Platt scaling is applied** to every family; the app now
  shows calibrated probabilities and the metrics use the same kind of number.
- 5 seeds: mean test ROC-AUC 0.796. Random split 0.854 (3 seeds) vs scaffold
  0.796; the 3-seed random figure was superseded by the 5-seed rerun above
  (0.853 ± 0.016).
- SHAP: exact TreeSHAP, about 0.8 s per molecule per assay.

### Not demonstrated
- A real Google login, a real Supabase read/write, and installation on a
  physical phone (no credentials or device).
- Community Cloud memory use (measured only on this laptop).

---

## Web release (9 December 2026)

Goal: a public website that works on every device, installs like an app, lets
guests use every tool with nothing stored about them, and saves work only when a
signed-in user asks.

### Phase 0 — plan
Compared free hosts with current limits: Streamlit Community Cloud (690 MB–2.7 GB,
2 CPU, sleeps after 12 h), Hugging Face Spaces (CPU Basic 16 GB, but Gradio and
Docker Spaces now need PRO, and Streamlit is a Docker template), Render (512 MB,
spins down after 15 min, free Postgres deleted after 30 days). Chose Community
Cloud, `st.login` + Google OIDC, and Supabase free Postgres. Cost $0/month.

### Phase 1 — deployable build
- `requirements.txt`: runtime only, every version pinned, `streamlit[auth]`,
  Authlib 1.9.11 and httpx 0.29.0 pinned; XGBoost moved to `requirements-dev.txt`.
- Clean install tested in a fresh virtual environment: all packages import, a
  Random Forest loads, `predict_all` returns a real result, XGBoost is absent.
- 12 Random Forests re-dumped with `joblib(compress=3)`: 330 MB → 79 MB. Each
  model's predictions on the example molecules were compared before and after
  (max difference 1.1e-16 on two models, exactly 0 on ten). No retraining.
- Originals kept in `assets/models_full/` (gitignored). LR and XGBoost model files
  stay out of the deployed build; their numbers remain as saved metrics.
- `.gitignore`, `.streamlit/secrets.toml.example`, `db/schema.sql`.
- Fonts served locally (`static/fonts/`, 236 KB) instead of Google Fonts; 3Dmol.js
  was already local. No secrets were ever committed (the project was not a git
  repository before this release).

### Phase 2 — guest mode
- New `utils/auth.py`: guests are the default, `st.user` is only read when a
  complete `[auth]` block exists.
- Sidebar: Account block, exact privacy sentence, `Clear all my data`.
- `scripts/test_web.py`: 15/15 PASS — no login wall, guest analysis works,
  no Save button for guests, nine pages, PWA files 200.

### Phase 3 — sign-in and saving
- `utils/account.py` (Supabase REST with the service key, always filtered by the
  signed-in email), `utils/saving.py` (snapshot, restore, Save button, auto-save
  off by default), new **My Saved Work** page.
- `scripts/test_login_button.py`: button renders and starts the Google redirect
  (fake client id). A completed login and a real database write are NOT tested —
  no OAuth client or Supabase project exists yet.

### Phase 4 — installable web app
- Manifest, icons, service worker and theme meta already served; install
  instructions added to the sidebar and the guide.
- Honest limit: every Streamlit page is rendered by the server, so the installed
  icon still needs a network connection. It is a PWA, not a native app.

### Phase 5 — sleeping and offline backup
- `.github/workflows/keepalive.yml` pings `/_stcore/health` every 6 h.
- `run_offline.bat`, `scripts/make_offline_backup.py` →
  `dist/druglens_offline_backup_2026-12-09.zip` (74 files, 77 MB zipped). The zip
  was extracted and started on port 8502; `/_stcore/health` returned 200.

### Phase 6 — tests
- `scripts/verify.py`, `scripts/test_web.py`, `scripts/test_persist.py`,
  `scripts/screenshots.py` re-run; results in the final report.

### Phase 7 — claims corrected
- README rewritten for the web release.
- `docs/guide.html` corrected: cover wording, 12 deployed models (not 36), "no
  accounts"/"no cloud"/"no data leaves the machine", the PWA limitation, fonts,
  and the Windows path in the run instructions.
- New `DEPLOY.md` with exact host, OAuth, database and verification steps.

### Not demonstrated
- A real Google login and a real Supabase read/write (no credentials yet).
- A physical phone; installation on a real device.
- Community Cloud memory use on the host (measured only on this laptop).

---

## Earlier task — persistence

- `utils/persist.py` + `static/druglens-persist.js` keep small inputs across pages
  and a refresh in `sessionStorage`; results are re-computed, never replayed.
  `Clear all my data` clears both stores after an in-page confirmation.
- `app.py` keeps three U+FE0F variation selectors inside valid UTF-8 emoji; the
  file decodes as UTF-8 and parses with `ast`.
