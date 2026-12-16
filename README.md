# TeamUp (Streamlit + SQLite / Postgres)

## Run locally (SQLite file, with demo accounts)
    python -m venv venv
    venv\Scripts\activate        (Mac/Linux: source venv/bin/activate)
    pip install -r requirements.txt
    streamlit run app.py
Demo logins: student@college.edu / student123, sample@college.edu / sample123, leader@college.edu / leader123.
Delete `teamup.db` to reset.

## Put it online with permanent data
1. Make a free Postgres database (for example at neon.tech) and copy its connection string.
2. Upload this folder to a GitHub repository (`teamup.db` and `secrets.toml` are git-ignored).
3. At share.streamlit.io: Create app > pick the repo > main file `app.py`.
4. Before deploying, open Advanced settings > Secrets and paste:
       DATABASE_URL = "postgresql://..."
       LEADER_CODE = "your-own-code"
5. Deploy and share the link.

With DATABASE_URL set, no demo accounts are created. Sign up as a student, and as a leader
using your LEADER_CODE. Local runs without DATABASE_URL keep using the SQLite file.

## Leader accounts
The sign-up page shows no leader option. Leaders open the private sign-up link
`http://localhost:8501/?leader=1` (online: `https://yourapp.streamlit.app/?leader=1`),
sign up, and enter the LEADER_CODE. Only share that link with real leaders.


### Team leader registration
Set `LEADER_CODE` in Streamlit Community Cloud → App settings → Secrets. On the Sign up tab, enable “Register this account as a team leader” and enter that private code. Existing student and leader accounts use the same Log in form.

### Appearance
Use the Dark mode toggle at the top of the sign-in page or in the signed-in sidebar to switch themes.


Performance update: PostgreSQL connections are reused through a small connection pool. Successful event posts, event requests, group creation, and group applications display a confirmation and navigate to the relevant page.
