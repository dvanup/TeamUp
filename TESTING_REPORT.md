# TeamUp redesign — testing report

## Checks executed

| Check | Result | Notes |
|---|---|---|
| Python AST parsing | PASS | `app.py` and `db.py` parsed successfully. |
| Python bytecode compilation | PASS | Both Python files compiled with `py_compile`. |
| Isolated SQLite initialization | PASS | A temporary test database was initialized; the supplied `teamup.db` was not used for writes. |
| Student and leader account creation/login | PASS | Created test-only student and leader accounts and verified password login. |
| Profile update | PASS | Updated a test account's year, branch and skills. |
| Event creation/deletion | PASS | Created and deleted a test event. |
| Group creation | PASS | Created test groups using the existing schema. |
| Application submission | PASS | Submitted test applications to test groups. |
| Application approval | PASS | Pending application transitioned to Accepted. |
| Application rejection | PASS | Pending application transitioned to Rejected. |
| Group search/count and pagination queries | PASS | Exercised bounded group/event queries and the new group-count helper. |
| Image BLOB round-trip | PASS | Stored a generated PNG in a test group and verified the retrieved bytes were identical. |
| Supplied local database integrity | PASS | SQLite `PRAGMA integrity_check` returned `ok`. |
| Supplied local database preservation | PASS | Verified the delivered `teamup.db` is byte-for-byte identical to the uploaded database. |
| CSS structural check | PASS | Light/dark CSS braces balanced; mobile breakpoints and image-toolbar suppression selectors are present. |

## Not executed / requires deployment access

- **Streamlit app launch and widget runtime:** not executed because Streamlit is not installed in this environment.
- **Neon PostgreSQL integration:** not executed because no live `DATABASE_URL` credentials were supplied. No live database was contacted or modified.
- **End-to-end browser workflows:** not executed; the Streamlit UI was not running in a browser.
- **Android/device visual testing:** not executed. Responsive CSS includes breakpoints for phone, tablet and desktop layouts, but actual 360, 375, 390, 430 px and tablet screenshots still need to be checked on devices or browser emulation.
- **Full photo preview interaction:** code-inspected only; image bytes and thumbnail storage were exercised, but the Streamlit dialog itself could not be launched.
- **Streamlit Cloud deployment:** not executed; requires access to the existing GitHub repository and Streamlit Community Cloud app.

## Preservation and deployment notes

- Existing database tables and columns are retained; no destructive migration was added.
- Existing Neon secret names remain `DATABASE_URL` and `LEADER_CODE`.
- The supplied local `teamup.db` was included unchanged.
- The uploaded ZIP contained a large local virtual environment and Git internals. These were intentionally excluded from the delivery archive; dependencies are declared in `requirements.txt` and the existing repository history remains in GitHub.
- New uploads retain their original bytes. Older images already downscaled by the original upload path cannot be reconstructed to their former resolution.
