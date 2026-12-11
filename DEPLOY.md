# Deploy DrugLens AI (guest site)

Target: **Streamlit Community Cloud**, free, public repo, no login needed.
The app runs as a guest site: sign-in and saving are switched off when no
secrets are set, and every tool still works.

## 1. Push the code to GitHub

```bash
git init
git add app.py utils assets/models assets/results assets/data/tox21_clean.csv.gz \
        assets/data/examples.json static .streamlit .github \
        requirements.txt .gitignore README.md DATA_CARD.md model_card.md DEPLOY.md db/schema.sql
git commit -m "DrugLens AI guest web app"
git branch -M main
git remote add origin https://github.com/<you>/druglens-ai.git
git push -u origin main
```

The repo must be **public** for a free app. `.gitignore` keeps `.venv/`,
`.streamlit/secrets.toml`, `logs/`, `assets/models_full/` and the files that the
app does not open at runtime out of git.

## 2. Deploy on Streamlit Community Cloud

1. Go to <https://share.streamlit.io> and sign in with GitHub.
2. **Create app** → "Yup, I have an app" → repository `druglens-ai`, branch
   `main`, main file `app.py`.
3. **Advanced settings** → Python **3.14** (its default is 3.12; both work,
   because `rdkit==2026.9.3` ships a Linux wheel for each).
4. App URL: pick a subdomain, for example `druglens-ai`.
   It becomes `https://druglens-ai.streamlit.app`.
5. **Deploy**. The first build takes a few minutes: RDKit, scikit-learn, SHAP.

No secrets are needed for the guest site. Do not paste a `secrets.toml`.

## 3. Update the live site

The display choice uses a small local component in `static/persist_component/`;
keep that folder with the code. No secret and no new package are needed.

Push to `main`. Community Cloud rebuilds the app by itself in about a minute
for code and data changes; a change to `requirements.txt` rebuilds the
environment and takes longer.

```bash
git add -A
git commit -m "Update the guest site"
git push
```

## 4. Limits of the free host

- About 690 MB to 2.7 GB memory, 1 GB storage, one app per repo.
- Sleeps after about 12 hours without traffic; the next visit wakes it and
  takes a few seconds.
- Runs in the United States only. Uploads are capped at 200 MB per file.

The app holds 12 compressed Random Forest models (about 64 MB) and reads the
metrics in `assets/results/`. If the host reports a memory error, load models
one assay at a time; do not change the models or the numbers.

## 5. Sign-in and saving (not used)

This copy is guest only. The app has no sign-in button and no saved-work page,
so there are no secrets to add. `utils/auth.py`, `utils/account.py`,
`utils/saving.py` and `db/schema.sql` stay in the repository for reference, but
nothing calls the sign-in or database code.
