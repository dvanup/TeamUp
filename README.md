# TeamUp — Student Skill and Team Matching Platform

TeamUp is the existing Streamlit application for students to discover campus events, create project groups, match skills, and apply to join teams. Team leaders can publish events and review student event requests. The application uses **Neon PostgreSQL in deployment** when `DATABASE_URL` is configured and retains SQLite for local development. The Streamlit, Python, Neon/PostgreSQL and Pillow toolchain has not been replaced.

## Features

- Student and team-leader registration and login.
- Protected team-leader registration using `LEADER_CODE`.
- Student dashboard, group creation, group discovery, applications and profile editing.
- Leader dashboard, event publishing and event-request review.
- Skill matching, team capacity checks and application approval/rejection.
- Event and group photo uploads stored in the existing database columns.
- Full-resolution photo preview with a separately generated thumbnail.
- Session-persistent light/dark theme and mobile-accessible Back, Home, navigation and Logout controls.

## Project structure

```text
teamup_st/
├── app.py                     # Streamlit UI, pages, routing and session state
├── db.py                      # SQLite/Neon database access and operations
├── style.css                  # Shared and light-theme styling
├── dark_theme.css             # Dark-theme overrides
├── requirements.txt           # Python dependencies
├── .streamlit/
│   ├── config.toml             # Streamlit server/theme settings
│   └── secrets.toml.example    # Example secret names (no real credentials)
├── teamup.db                  # Existing local SQLite database; preserve/back up
└── README.md
```

## Requirements

- Python 3.10 or newer (Python 3.11 is a suitable deployment choice).
- Streamlit.
- Pillow.
- `psycopg2-binary` for Neon PostgreSQL deployments.

## Local installation and execution

From the project directory:

```bash
python -m venv .venv
```

Activate the environment:

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

```bash
# macOS / Linux
source .venv/bin/activate
```

Install and run:

```bash
pip install -r requirements.txt
streamlit run app.py
```

If `DATABASE_URL` is not configured, TeamUp uses the included `teamup.db` SQLite file. **Back up this file before making local changes or replacing project files** if it contains records you need. On a brand-new local database only, the app seeds demo accounts:

- Student: `student@college.edu` / `student123`
- Student: `sample@college.edu` / `sample123`
- Leader: `leader@college.edu` / `leader123`

These demo credentials are for local development only. Do not use them on a public deployment.

## Neon PostgreSQL configuration

1. Keep using the existing Neon project and database; this update does not replace the database or reset its records.
2. Copy the existing Neon connection string from the Neon dashboard.
3. Set the existing Streamlit secret name `DATABASE_URL` to that connection string.
4. Set `LEADER_CODE` to the existing private leader-registration code.
5. Do not commit real secrets to GitHub.

The app reads secrets from Streamlit Secrets first (and environment variables as fallback). The expected `.streamlit/secrets.toml` shape is:

```toml
DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
LEADER_CODE = "your-existing-private-code"
```

Use your actual existing values; do not copy the placeholders above. The project retains the existing table structure. Startup creates only additive indexes with `CREATE INDEX IF NOT EXISTS`; no table or user data is dropped or reset.

## GitHub replacement instructions

1. Back up the current GitHub repository and the local `teamup.db` if you need its local records.
2. Extract the updated ZIP.
3. Replace the tracked project source files in the existing repository with the extracted files. Keep the existing repository and branch.
4. Do not upload `.venv/`, `.git/`, `.streamlit/secrets.toml`, database credentials, or other private secrets.
5. Commit and push the updated source files to the same branch used by Streamlit Community Cloud.

Example commands after copying the updated files into your existing repository:

```bash
git add app.py db.py style.css dark_theme.css README.md requirements.txt .streamlit/config.toml .streamlit/secrets.toml.example
git commit -m "Improve TeamUp UI, mobile navigation and image previews"
git push origin main
```

If your production branch is not `main`, use that existing branch name. Avoid committing `teamup.db` to a public repository unless that is explicitly part of your existing deployment workflow.

## Streamlit Community Cloud deployment

1. Open the existing app in Streamlit Community Cloud.
2. Confirm it still points to the same GitHub repository, branch and `app.py` entry point.
3. Keep the existing Secrets names and values (`DATABASE_URL`, `LEADER_CODE`).
4. Push the updated source to the configured branch and reboot/redeploy the app.
5. Confirm the app connects to the existing Neon database and that student and leader login work.

No Neon migration or data reset is required for this update. Keep a backup of the database before deployment as a normal operational precaution.

## Navigation and mobile use

Authenticated pages include a compact top navigation row with Back, Home, theme and Logout controls. The **Open navigation** menu is rendered in the main page area, so navigation is not dependent on the collapsible sidebar on Android. The sidebar remains available on wider screens. Explore Events and other authenticated pages share the same route history and navigation controls.

## Performance and data handling

- Neon connections use a bounded `ThreadedConnectionPool` cached as a reusable resource.
- List queries have limits/offset support and indexes cover common event, group and application lookups.
- Group search is performed in SQL; application status for displayed groups is fetched in a batch.
- Public event data is cached briefly; user-specific records are not stored in a shared data cache.
- Photo thumbnails are generated separately and cached; original uploaded bytes remain in the existing database image fields.
- Cache invalidation is performed for event mutations that affect the public event list.

## Verification notes

The source can be syntax-checked and database operations can be exercised against an isolated temporary SQLite database without touching production records. Live Neon authentication, Streamlit Cloud deployment and Android browser/device testing require the deployment's actual secrets and device/browser access; these cannot be certified from the ZIP alone.
