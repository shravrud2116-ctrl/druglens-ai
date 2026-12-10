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

## 5. Turn on sign-in and saving (optional)

The code is already in `utils/auth.py`, `utils/saving.py`, `utils/account.py`
and `db/schema.sql`. It stays off until you add secrets. Status: **not yet run
with real keys**, so treat the first test below as the real check.

**Auth0 (email and password):**

1. Create a free tenant at <https://auth0.com>, then **Applications → Create
   Application → Regular Web Application**, named DrugLens AI.
2. In its Settings, set **Allowed Callback URLs** to
   `https://druglens-ai.streamlit.app/oauth2callback`, **Allowed Logout URLs**
   and **Allowed Web Origins** to `https://druglens-ai.streamlit.app`. Save.
3. Copy the **Domain**, **Client ID** and **Client Secret**.
4. **Authentication → Database → Username-Password-Authentication**: switch on
   **Require Email Verification**, so an unverified address cannot sign in.
5. **Applications → APIs → Create API**: name DrugLens, identifier
   `https://druglens-api`, signing algorithm RS256.
6. **Actions → Library → Build Custom**, trigger **Login / Post Login**, and add
   one claim so Supabase trusts the token:
   `api.accessToken.setCustomClaim("role", "authenticated");`
   Then deploy the action and attach it to the **Login** flow.

**Supabase (storage):**

1. Create a free project at <https://supabase.com> (the free plan gives 500 MB
   and pauses after 7 days with no activity; you can restore it within a year).
2. **SQL Editor** → paste all of `db/schema.sql` → Run.
3. **Authentication → Third-party auth → Auth0**: add your tenant id and
   region (from the Auth0 domain), so Supabase accepts those tokens.
4. **Project Settings → API**: copy the **Project URL** and the **anon public
   key**. Do not use the `service_role` key.

**Streamlit secrets:**

Copy the four values into the app's **Settings → Secrets**, using the shape in
`.streamlit/secrets.toml.example` (`[auth]`, `[auth.auth0]`, `[supabase]`).
Save: the app restarts. Never paste these values into a chat or a commit.

**Test:** open the app, press **Log in to save your work**, make an account,
analyze a molecule, press **Save my work**, then open **My Saved Work**. If the
row is missing, check the Auth0 callback URL and the `role` claim first.
