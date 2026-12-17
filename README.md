# TeamUp — Student Skill and Team Matching Platform

TeamUp is the existing Streamlit application backed by SQLite for local development
and Neon PostgreSQL when `DATABASE_URL` is configured. Student and team-leader
authentication, leader access-code registration, events, groups, applications,
profile editing, image uploads, and light/dark appearance are retained.

## Run locally

```bash
python -m venv .venv
# Windows PowerShell:
.venv\\Scripts\\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Local runs without `DATABASE_URL` use `teamup.db`. A fresh local database is
initialized with demo accounts:

- Student: `student@college.edu` / `student123`
- Student: `sample@college.edu` / `sample123`
- Leader: `leader@college.edu` / `leader123`

The included `teamup.db` is the local database from the supplied project. Keep a
backup before replacing it if it contains data you need. The database file is
ignored by Git so it is not uploaded to Streamlit Community Cloud.

## Deploy with Neon + Streamlit Community Cloud

1. Keep the existing Neon PostgreSQL database and its connection string.
2. Push the project files to the existing GitHub repository. Do not commit
   `.streamlit/secrets.toml`, database dumps, passwords, or API credentials.
3. In Streamlit Community Cloud, keep the existing app/repository/branch and
   main file path (`app.py`, or the existing path configured for your app).
4. Preserve the current Secrets. The app continues to read `DATABASE_URL` and
   `LEADER_CODE` with those exact names. No secret-name change is required.
5. Redeploy/reboot the app after the GitHub update. No database migration is
   required; startup adds only non-destructive indexes with `IF NOT EXISTS`.

Example Secrets format (use your existing real values; do not copy placeholders):

```toml
DATABASE_URL = "postgresql://..."
LEADER_CODE = "your-existing-private-code"
```

## Navigation and mobile use

A compact in-page navigation bar is available on every authenticated page,
including Back, Home, Menu, and Log out. The Streamlit sidebar remains available
on desktop and can still be opened on mobile. Explore Events also supports
returning through the navigation history.

## Performance and reliability changes

- Neon connections are reused through a bounded thread-safe connection pool,
  with a short-timeout direct-connection fallback if the pool is temporarily full.
- Connections are rolled back before being returned to the pool.
- Additive indexes cover event status/date, group owner/creation time, and
  application group/status and user/creation time.
- Event, group, and application list reads have sensible limits and support
  offsets for further pages.
- Group search is performed in SQL, and a batch application-state lookup avoids
  per-card database queries.
- Image thumbnails are cached by image bytes; full-photo preview uses the
  original stored image and does not crop it.
- Private user-specific database records are not placed in shared Streamlit data
  caches.

## Images and themes

Uploaded photos continue to be stored in the existing database. Cards show a
thumbnail; **View full photo** opens the original image in a dialog. Both light
and dark theme styles are retained.

## Notes

- Streamlit Community Cloud must have access to the same Neon database as before.
- The app's Python code can be syntax-checked locally, but a real Neon connection
  and Android/browser visual testing require your deployment credentials and
  devices; those cannot be verified from this source archive alone.
