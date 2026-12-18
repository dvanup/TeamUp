# TeamUp — University Skill and Team Matching Platform

TeamUp is a Streamlit-based collaboration platform that connects university students with project teammates, hackathon groups, and campus events. It supports both **Neon PostgreSQL** (for production deployment on Streamlit Community Cloud) and **SQLite** (for local development).

## Project Structure

```text
teamup_st/
├── .streamlit/
│   ├── config.toml              # Light/dark base theme, typography, and minimal toolbar
│   └── secrets.toml.example     # Template for DATABASE_URL and LEADER_CODE
├── .gitignore
├── app.py                       # Main Streamlit application, routing, and UI pages
├── db.py                        # PostgreSQL (Neon) & SQLite data layer with pooling
├── style.css                    # Modern SaaS light-theme and responsive mobile styles
├── dark_theme.css               # Dark-theme overrides
├── requirements.txt             # Python dependencies
├── teamup.db                    # Local SQLite database (ignored by Git)
└── README.md
```

## Dependencies

- `streamlit>=1.49`
- `Pillow>=9.0`
- `psycopg2-binary>=2.9.9`

## Local Installation and Execution

1. Create and activate a virtual environment:

```powershell
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the application:

```bash
streamlit run app.py
```

When `DATABASE_URL` is not set, TeamUp uses the local `teamup.db` SQLite file. On a fresh local database, demo accounts are seeded automatically:

- **Student**: `student@college.edu` / `student123`
- **Student**: `sample@college.edu` / `sample123`
- **Leader**: `leader@college.edu` / `leader123`

## Neon PostgreSQL & Streamlit Secrets Configuration

TeamUp uses the exact secret names `DATABASE_URL` and `LEADER_CODE`:

```toml
DATABASE_URL = "postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require"
LEADER_CODE = "your-private-leader-access-code"
```

- For **local testing against Neon**, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill in your credentials (never commit `.streamlit/secrets.toml`).
- For **Streamlit Community Cloud**, paste those keys in **App Settings → Secrets**.
- All schema initialization (`CREATE TABLE IF NOT EXISTS`) and index creation (`CREATE INDEX IF NOT EXISTS`) are additive and non-destructive.

## GitHub Upload Instructions

1. Extract the updated `teamup_st_updated.zip` archive.
2. Replace the files in your local Git repository (`app.py`, `db.py`, `style.css`, `dark_theme.css`, `requirements.txt`, `README.md`, `.streamlit/config.toml`, `.streamlit/secrets.toml.example`, `.gitignore`).
3. Verify `.streamlit/secrets.toml` and `teamup.db` are **not** staged:

```bash
git status
git add app.py db.py style.css dark_theme.css requirements.txt README.md .streamlit/config.toml .streamlit/secrets.toml.example .gitignore
git commit -m "Redesign TeamUp UI/UX, mobile navigation, and performance"
git push origin main
```

## Streamlit Community Cloud Deployment

1. Open [share.streamlit.io](https://share.streamlit.io) and select your existing TeamUp app (or create a new app pointing to your GitHub repository and branch).
2. Set the main file path to `app.py`.
3. Ensure **Settings → Secrets** contains your existing `DATABASE_URL` and `LEADER_CODE`.
4. Reboot or redeploy the app after pushing to GitHub.
