"""SQLite data layer for TeamUp."""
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
            self._pool.putconn(self._conn)

    def __enter__(self):
        self._conn.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        return self._conn.__exit__(exc_type, exc, tb)


def _connect():
    if PG:
        # Streamlit reruns the script often. Reusing a small pool avoids a fresh
        # network/TLS/database handshake for every SELECT and INSERT.
        try:
            import streamlit as st
            from psycopg2.pool import ThreadedConnectionPool
            @st.cache_resource
            def _pool(url):
                import psycopg2.extras
                return ThreadedConnectionPool(
                    1, 8, url, cursor_factory=psycopg2.extras.RealDictCursor,
                    connect_timeout=10, keepalives=1, keepalives_idle=30,
                    keepalives_interval=10, keepalives_count=3
                )
            pool = _pool(DATABASE_URL)
            return _PooledConnection(pool, pool.getconn())
        except Exception:
            import psycopg2.extras
            return psycopg2.connect(DATABASE_URL, cursor_factory=psycopg2.extras.RealDictCursor,
                                    connect_timeout=10)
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


# ---------- events ----------
def add_event(title, category, date, venue, info, link, photo, status="posted", requested_by=None):
    return run("INSERT INTO events(title,category,date,venue,info,link,photo,status,requested_by) VALUES(?,?,?,?,?,?,?,?,?)",
               (title, category, date, venue, info, link, photo, status, requested_by))


def events(status="posted"):
    return rows("SELECT e.*, u.name AS requester FROM events e LEFT JOIN users u ON u.id=e.requested_by "
                "WHERE e.status=? ORDER BY e.date", (status,))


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


def open_groups(uid):
    return rows(_G + "WHERE g.owner_id<>? ORDER BY g.created DESC", (uid,))


def my_groups(uid):
    return rows(_G + "WHERE g.owner_id=? ORDER BY g.created DESC", (uid,))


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


def group_apps(gid):
    return rows("SELECT * FROM applications WHERE group_id=? ORDER BY created", (gid,))


def my_apps(uid):
    return rows("SELECT a.*, g.title, g.phone AS group_phone, u.name AS owner_name FROM applications a "
                "JOIN groups g ON g.id=a.group_id JOIN users u ON u.id=g.owner_id "
                "WHERE a.user_id=? ORDER BY a.created DESC", (uid,))


def decide(app_id, status):
    """Accept or reject. Returns an error string, or None on success."""
    a = row("SELECT * FROM applications WHERE id=?", (app_id,))
    g = row(_G + "WHERE g.id=?", (a["group_id"],))
    if status == "Accepted" and g["members"] >= g["size"]:
        return "The team is already full."
    run("UPDATE applications SET status=? WHERE id=?", (status, app_id))
    return None


def init():
    for stmt in SCHEMA.split(";"):
        if stmt.strip():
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
