# TeamUp — Student Collaboration Platform

TeamUp is the existing Streamlit application for campus events, student project
groups and skill-based team matching. This release is a UI/UX and reliability
upgrade of the original codebase; it is not a replacement application.

## Existing architecture

- **UI:** Streamlit (`app.py`) with shared light/dark CSS (`style.css`,
  `dark_theme.css`).
- **Database:** Neon PostgreSQL when `DATABASE_URL` is configured; local SQLite
  (`teamup.db`) remains the development fallback.
- **Authentication:** existing PBKDF2 password hashing, student/leader roles,
  and leader access-code registration.
- **Data:** existing users, events, groups, applications and photo BLOBs are
  retained. No destructive schema migration is included.
- **Deployment:** GitHub repository deployed with Streamlit Community Cloud.

## Project structure

```text
teamup_st/
├── app.py
├── db.py
├── style.css
├── dark_theme.css
├── requirements.txt
├── README.md
├── teamup.db                 # supplied local DB; ignored by Git
└── .streamlit/
    ├── config.toml
    └── secrets.toml.example
```

The delivered source ZIP omits the uploaded virtual environment and Git internals.
Install dependencies from `requirements.txt` in your own environment. The local
`teamup.db` is included unchanged in the ZIP for continuity, but remains excluded
from Git commits.

## Features retained and improved

- Student and leader login/registration, including the existing leader access code.
- Student dashboard with profile summary, application highlights, recommended
  groups, campus events and quick actions; dedicated profile and applications pages.
- Leader dashboard with event statistics, request attention list and event actions.
- Event exploration and leader event lists with bounded pagination.
- Group search with SQL-side filtering and pagination.
- Group creation, applications, approval/rejection and team management.
- Dedicated student profile editor.
- Responsive Back, Home, hamburger-style navigation and Logout controls on every
  authenticated page.
- Session-scoped light/dark appearance.
- Database-backed image uploads, thumbnails and a separate full-photo dialog.
- Public event reads are cached briefly; private user records are not shared through
  `st.cache_data`.

## Requirements

- Python 3.9 or newer (use a currently supported Python release).
- Packages listed in `requirements.txt`.
- Neon PostgreSQL database for hosted deployment; SQLite is used locally when
  `DATABASE_URL` is absent.

## Local installation and execution

```bash
python -m venv .venv

# Windows PowerShell
.venv\\Scripts\\Activate.ps1

# macOS / Linux
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

Without `DATABASE_URL`, the app uses `teamup.db` in the project directory. A
fresh SQLite database is initialized with demo accounts only when the local
users table is empty. The supplied local database is included as-is; do not
overwrite it if it contains records you need. Back it up before local experiments.

## Neon PostgreSQL and Streamlit Secrets

The existing secret names are preserved:

```toml
DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
LEADER_CODE = "your-existing-private-code"
```

1. Open your existing Neon project and copy its pooled or direct PostgreSQL
   connection string (use SSL as required by Neon).
2. In Streamlit Community Cloud, open the app's **Settings → Secrets**.
3. Keep the existing `DATABASE_URL` and `LEADER_CODE` names and values. Do not
   paste real credentials into source files or commit them to Git.
4. For local hosted-database testing only, create
   `.streamlit/secrets.toml` using the same keys. This file is Git-ignored.
5. The application initializes missing tables and adds indexes with
   `CREATE INDEX IF NOT EXISTS`. Existing tables and records are not dropped,
   truncated, or reset. No schema migration is required for this UI release.

A template is provided at `.streamlit/secrets.toml.example`.

## GitHub replacement instructions

1. Download and extract the updated ZIP.
2. Back up your current GitHub repository and confirm it points to the expected
   Streamlit app entry point (`app.py`).
3. Replace the tracked source files with the updated files:
   `app.py`, `db.py`, `style.css`, `dark_theme.css`, `requirements.txt`,
   `.streamlit/config.toml`, and `README.md`.
4. Keep your real `.streamlit/secrets.toml` local only; do not upload it.
5. Do not commit `teamup.db` to Git. It is included in this ZIP only to preserve
   the supplied local-development database.
6. Commit and push the changes to the same branch used by Streamlit Community
   Cloud.

Example commands from the extracted project folder:

```bash
git status
git add app.py db.py style.css dark_theme.css requirements.txt README.md .streamlit/config.toml
git commit -m "Redesign TeamUp UI and improve mobile experience"
git push origin main
```

If your deployment branch is not `main`, use that existing branch instead.

## Streamlit Community Cloud deployment

1. Keep the existing app, repository, branch and main file path.
2. Confirm the existing Secrets still contain `DATABASE_URL` and `LEADER_CODE`.
3. Push the updated source files to GitHub.
4. In Streamlit Community Cloud, open the app and use **Reboot** if it does not
   automatically redeploy from the new commit.
5. Check the deployment logs for dependency or database connection errors.
6. Verify login, role-specific navigation, event/group workflows and photo preview.

Do not point the deployment at a new Neon database unless you intend to migrate
records separately. This release does not perform data migration.

## Images: important compatibility note

New image uploads are stored using their original uploaded bytes, then rendered
as cached thumbnails in cards. **View Full Photo** opens a separate responsive
preview with a Close control. The original image BLOBs already in the supplied
database are not rewritten. Older uploads that were previously resized by the
original `db.compress()` function cannot be restored to their former resolution.

The upload size is capped by Streamlit's 12 MB setting. Increase
`server.maxUploadSize` in `.streamlit/config.toml` if your use case requires it.

## Performance and safety notes

- Neon connections use a bounded threaded connection pool.
- Event, group and application reads have bounded limits; event and group discovery
  screens paginate.
- Group search is filtered in SQL and application state is fetched in a batch.
- Existing additive indexes cover event status/date, group owner/creation time,
  and application group/status and user/creation time.
- Short-lived caching is limited to public event pages and image-derived
  thumbnails. Per-user profile/application/group data is not placed in shared
  data caches.
- Authentication continues to use PBKDF2 password hashing and parameterized SQL.
- No credentials are stored in the source code.

## Verification report

See [TESTING_REPORT.md](TESTING_REPORT.md) for the exact checks executed,
their results, and tests that still require Neon credentials or browser/device
access.
