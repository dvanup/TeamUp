"""PostgreSQL (Neon) and SQLite data layer for TeamUp."""
import hashlib
import hmac
import io
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

DB_PATH = Path(__file__).parent / "teamup.db"


def _secret(name, default=None):
    """Read a setting from environment variables or Streamlit secrets."""
    v = os.environ.get(name)
    if v:
        return v
    try:
        import streamlit as st
        return st.secrets.get(name, default)
    except Exception:
        return default


DATABASE_URL = _secret("DATABASE_URL")  # set -> hosted Postgres; empty -> local SQLite file
PG = bool(DATABASE_URL)
LEADER_CODE = _secret("LEADER_CODE", "")  # configure a private value in Streamlit Secrets before enabling leader signup

try:
    import psycopg2
    _INTEGRITY = (sqlite3.IntegrityError, psycopg2.IntegrityError)
except ImportError:
    _INTEGRITY = (sqlite3.IntegrityError,)

PK = "SERIAL PRIMARY KEY" if PG else "INTEGER PRIMARY KEY"
BLOB = "BYTEA" if PG else "BLOB"
SCHEMA = f"""
CREATE TABLE IF NOT EXISTS users(
  id {PK}, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  salt TEXT NOT NULL, pw_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'student',
  year TEXT, branch TEXT, skills TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS events(
  id {PK}, title TEXT NOT NULL, category TEXT, date TEXT NOT NULL,
  venue TEXT NOT NULL, info TEXT NOT NULL, link TEXT, photo {BLOB},
  status TEXT NOT NULL DEFAULT 'posted', requested_by INTEGER REFERENCES users(id));
CREATE TABLE IF NOT EXISTS groups(
  id {PK}, owner_id INTEGER NOT NULL REFERENCES users(id),
  title TEXT NOT NULL, kind TEXT, info TEXT NOT NULL, skills TEXT NOT NULL,
  size INTEGER NOT NULL, phone TEXT NOT NULL, photo {BLOB},
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS applications(
  id {PK}, group_id INTEGER NOT NULL REFERENCES groups(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id), name TEXT NOT NULL, phone TEXT NOT NULL,
  year TEXT, branch TEXT, skills TEXT, message TEXT, status TEXT NOT NULL DEFAULT 'Pending',
  created TEXT DEFAULT CURRENT_TIMESTAMP, UNIQUE(group_id, user_id));
"""

# Additive indexes only: safe for existing Neon and SQLite databases.
INDEXES = (
    "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role)",
    "CREATE INDEX IF NOT EXISTS idx_events_status_date ON events(status, date)",
    "CREATE INDEX IF NOT EXISTS idx_groups_owner_created ON groups(owner_id, created)",
    "CREATE INDEX IF NOT EXISTS idx_applications_group_status ON applications(group_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_applications_user_created ON applications(user_id, created)",
)


class _PooledConnection:
    """Small adapter: closing a query returns its connection to the pool."""
    def __init__(self, pool, conn):
        self._pool, self._conn = pool, conn
        self._returned = False

    def __getattr__(self, name):
        return getattr(self._conn, name)

    def close(self):
        if not self._returned:
            self._returned = True
            try:
                self._conn.rollback()
            except Exception:
                try:
                    self._pool.putconn(self._conn, close=True)
                except Exception:
                    pass
                return
            self._pool.putconn(self._conn)

    def __enter__(self):
        self._conn.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        return self._conn.__exit__(exc_type, exc, tb)


def _connect():
    if PG:
        import psycopg2
        import psycopg2.extras
        try:
            import streamlit as st
            from psycopg2.pool import ThreadedConnectionPool

            @st.cache_resource
            def _pool(url):
                return ThreadedConnectionPool(
                    1, 8, url, cursor_factory=psycopg2.extras.RealDictCursor,
                    connect_timeout=8, keepalives=1, keepalives_idle=30,
                    keepalives_interval=10, keepalives_count=3
                )

            pool = _pool(DATABASE_URL)
            try:
                return _PooledConnection(pool, pool.getconn())
            except Exception:
                # A short-lived direct connection handles temporary pool exhaustion.
                return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor,
                                        connect_timeout=8)
        except Exception:
            # Keep the app available if Streamlit's resource cache cannot initialize.
            return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor,
                                    connect_timeout=8)
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c

def _q(sql):
    return sql.replace("?", "%s") if PG else sql


def rows(sql, args=()):
    with closing(_connect()) as c:
        cur = c.cursor()
        cur.execute(_q(sql), args)
        return cur.fetchall()


def row(sql, args=()):
    r = rows(sql, args)
    return r[0] if r else None


def run(sql, args=()):
    """Run a write. For INSERT, returns the new row id."""
    insert = sql.lstrip().upper().startswith("INSERT")
    with closing(_connect()) as c:
        with c:
            cur = c.cursor()
            if PG and insert:
                cur.execute(_q(sql) + " RETURNING id", args)
                return cur.fetchone()["id"]
            cur.execute(_q(sql), args)
            return None if PG else cur.lastrowid


def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()


def compress(upload, max_side=1000):
    """Resize an uploaded image and return JPEG bytes (None if no/invalid file)."""
    if upload is None:
        return None
    try:
        from PIL import Image
        img = Image.open(upload).convert("RGB")
        img.thumbnail((max_side, max_side))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=82)
        return buf.getvalue()
    except Exception:
        return None


# ---------- users ----------
def create_user(name, email, pw, role="student", year="", branch="", skills=""):
    salt = secrets.token_hex(16)
    try:
        return run("INSERT INTO users(name,email,salt,pw_hash,role,year,branch,skills) VALUES(?,?,?,?,?,?,?,?)",
                   (name, email.lower(), salt, _hash(pw, salt), role, year, branch, skills))
    except _INTEGRITY:
        return None


def login(email, pw):
    u = row("SELECT * FROM users WHERE email=?", (email.lower(),))
    if u and hmac.compare_digest(u["pw_hash"], _hash(pw, u["salt"])):
        return u["id"]
    return None


def get_user(uid):
    return row("SELECT * FROM users WHERE id=?", (uid,))


def update_profile(uid, year, branch, skills):
    run("UPDATE users SET year=?, branch=?, skills=? WHERE id=?", (year, branch, skills, uid))


def count(table, where="1=1", args=()):
    return row(f"SELECT COUNT(*) n FROM {table} WHERE {where}", args)["n"]


def leader_stats():
    """Fetch all leader dashboard counts in a single database round-trip."""
    r = row(
        "SELECT "
        "(SELECT COUNT(*) FROM events WHERE status='posted') AS posted_events, "
        "(SELECT COUNT(*) FROM events WHERE status='requested') AS requested_events, "
        "(SELECT COUNT(*) FROM groups) AS total_groups, "
        "(SELECT COUNT(*) FROM users WHERE role='student') AS total_students"
    )
    return dict(r) if r else {"posted_events": 0, "requested_events": 0, "total_groups": 0, "total_students": 0}


# ---------- events ----------
def add_event(title, category, date, venue, info, link, photo, status="posted", requested_by=None):
    return run("INSERT INTO events(title,category,date,venue,info,link,photo,status,requested_by) VALUES(?,?,?,?,?,?,?,?,?)",
               (title, category, date, venue, info, link, photo, status, requested_by))


def events(status="posted", limit=60, offset=0):
    """Fetch a bounded event page; callers can request further pages with offset."""
    return rows("SELECT e.*, u.name AS requester FROM events e LEFT JOIN users u ON u.id=e.requested_by "
                "WHERE e.status=? ORDER BY e.date, e.id LIMIT ? OFFSET ?", (status, limit, offset))


def set_event_status(eid, status):
    if status == "deleted":
        run("DELETE FROM events WHERE id=?", (eid,))
    else:
        run("UPDATE events SET status=? WHERE id=?", (status, eid))


# ---------- groups ----------
_G = ("SELECT g.*, u.name AS owner_name, "
      "(SELECT COUNT(*) FROM applications a WHERE a.group_id=g.id AND a.status='Accepted')+1 AS members, "
      "(SELECT COUNT(*) FROM applications a WHERE a.group_id=g.id AND a.status='Pending') AS pending "
      "FROM groups g JOIN users u ON u.id=g.owner_id ")


def create_group(owner_id, title, kind, info, skills, size, phone, photo):
    return run("INSERT INTO groups(owner_id,title,kind,info,skills,size,phone,photo) VALUES(?,?,?,?,?,?,?,?)",
               (owner_id, title, kind, info, skills, size, phone, photo))


def open_groups(uid, search="", limit=60, offset=0):
    """Fetch a bounded group page and this user's application state in one batched lookup."""
    sql = _G + "WHERE g.owner_id<>? "
    args = [uid]
    if search:
        sql += "AND (LOWER(g.title) LIKE LOWER(?) OR LOWER(g.skills) LIKE LOWER(?) OR LOWER(COALESCE(g.kind,'')) LIKE LOWER(?)) "
        term = f"%{search.strip()}%"
        args.extend([term, term, term])
    sql += "ORDER BY g.created DESC LIMIT ? OFFSET ?"
    args.extend([limit, offset])
    result = rows(sql, tuple(args))
    if not result:
        return result
    gids = [g["id"] for g in result]
    marks = ",".join("?" for _ in gids)
    apps = rows(f"SELECT group_id, status FROM applications WHERE user_id=? AND group_id IN ({marks})",
                (uid, *gids))
    statuses = {a["group_id"]: a["status"] for a in apps}
    return [dict(zip(g.keys(), g), my_status=statuses.get(g["id"])) for g in result]


def my_groups(uid, limit=60, offset=0):
    return rows(_G + "WHERE g.owner_id=? ORDER BY g.created DESC LIMIT ? OFFSET ?", (uid, limit, offset))


def all_groups_overview(limit=30, offset=0):
    """Fetch student groups for leader overview (read-only)."""
    return rows(_G + "ORDER BY g.created DESC LIMIT ? OFFSET ?", (limit, offset))


def delete_group(gid):
    run("DELETE FROM groups WHERE id=?", (gid,))


# ---------- applications ----------
def apply(group_id, user_id, name, phone, year, branch, skills, message):
    try:
        run("INSERT INTO applications(group_id,user_id,name,phone,year,branch,skills,message) VALUES(?,?,?,?,?,?,?,?)",
            (group_id, user_id, name, phone, year, branch, skills, message))
        return True
    except _INTEGRITY:
        return False


def group_apps(gid, limit=100, offset=0):
    return rows("SELECT * FROM applications WHERE group_id=? ORDER BY created LIMIT ? OFFSET ?",
                (gid, limit, offset))


def my_apps(uid, limit=100, offset=0):
    return rows("SELECT a.*, g.title, g.phone AS group_phone, u.name AS owner_name FROM applications a "
                "JOIN groups g ON g.id=a.group_id JOIN users u ON u.id=g.owner_id "
                "WHERE a.user_id=? ORDER BY a.created DESC LIMIT ? OFFSET ?", (uid, limit, offset))


def decide(app_id, status):
    """Apply a decision atomically so concurrent approvals cannot overfill a group."""
    if status not in ("Accepted", "Rejected"):
        return "Invalid application status."
    with closing(_connect()) as c:
        with c:
            if not PG:
                c.execute("BEGIN IMMEDIATE")
            cur = c.cursor()
            cur.execute(_q("SELECT group_id FROM applications WHERE id=?"), (app_id,))
            a = cur.fetchone()
            if not a:
                return "This application no longer exists."
            gid = a["group_id"] if PG else a[0]
            cur.execute(_q("SELECT size FROM groups WHERE id=?" + (" FOR UPDATE" if PG else "")), (gid,))
            group = cur.fetchone()
            if not group:
                return "This group no longer exists."
            if status == "Accepted":
                cur.execute(_q("SELECT COUNT(*) FROM applications WHERE group_id=? AND status='Accepted'"), (gid,))
                accepted_row = cur.fetchone()
                accepted = accepted_row["count"] if PG else accepted_row[0]
                if accepted + 1 >= (group["size"] if PG else group[0]):
                    return "The team is already full."
            cur.execute(_q("UPDATE applications SET status=? WHERE id=?"), (status, app_id))
    return None


def init():
    for stmt in SCHEMA.split(";"):
        if stmt.strip():
            run(stmt)
    for stmt in INDEXES:
        run(stmt)
    if not PG and count("users") == 0:  # demo data only for local runs, never on a public site
        create_user("Event Leader", "leader@college.edu", "leader123", "leader")
        create_user("Demo Student", "student@college.edu", "student123", year="2nd year",
                    branch="CSE", skills="Python, UI/UX Design")
        sid = create_user("Sample Student", "sample@college.edu", "sample123", year="3rd year",
                          branch="IT", skills="Python, SQL")
        create_group(sid, "Smart Attendance App", "Mini-project",
                     "Face-based attendance system for our classroom. Need two more teammates.",
                     "Python, SQL, Presentation", 4, "9000000000", None)
        add_event("Campus Hackathon (sample)", "Hackathon", "2027-01-15", "Main auditorium",
                  "24-hour build event for teams of up to 4.", "", None)
