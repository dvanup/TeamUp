"""TeamUp: Student Skill and Team Matching Platform (Streamlit + PostgreSQL/SQLite)."""
import html
import io
import re
from datetime import date, datetime
from pathlib import Path

import streamlit as st

import db

st.set_page_config(
    page_title="TeamUp",
    page_icon=":material/groups:",
    layout="wide",
    initial_sidebar_state="expanded",
)


@st.cache_resource
def _setup():
    db.init()
    return True


with st.spinner("Connecting to TeamUp..."):
    _setup()


@st.cache_data(ttl=60, max_entries=4, show_spinner=False)
def public_events():
    """Cache serialization-safe public event records, not DB driver row objects."""
    result = []
    for record in db.events("posted", limit=60):
        item = dict(record)
        for field, value in tuple(item.items()):
            if isinstance(value, memoryview):
                item[field] = value.tobytes()
        result.append(item)
    return result


SKILLS = [
    "Python", "Java", "C/C++", "JavaScript", "HTML/CSS", "React", "SQL",
    "Machine Learning", "Data Analysis", "UI/UX Design", "Graphic Design",
    "Video Editing", "Presentation", "Public Speaking", "Content Writing",
    "Project Management", "Electronics/IoT", "Research",
]
YEARS = ["1st year", "2nd year", "3rd year", "4th year"]
GROUP_KINDS = ["Mini-project", "Hackathon", "Competition", "Research / Paper", "Startup idea", "Other"]
EVENT_KINDS = ["Hackathon", "Competition", "Workshop", "Seminar", "Cultural / Fest", "Other"]
AVATAR_COLORS = ["#4F46E5", "#0284C7", "#059669", "#7C3AED", "#D97706", "#DC2626"]

# Theme preference is stored per browser session and survives page navigation and logout.
st.session_state.setdefault("dark_mode", False)
_base_dir = Path(__file__).parent
_theme_css = (_base_dir / "style.css").read_text(encoding="utf-8")
if st.session_state["dark_mode"]:
    _theme_css += "\n" + (_base_dir / "dark_theme.css").read_text(encoding="utf-8")
st.html(f"<style>{_theme_css}</style>")


# ---------------- session & theme helpers ----------------
def _toggle_theme(widget_key):
    st.session_state["dark_mode"] = bool(st.session_state.get(widget_key, False))


def theme_toggle(widget_key):
    st.toggle(
        "Dark mode",
        value=st.session_state["dark_mode"],
        key=widget_key,
        on_change=_toggle_theme,
        args=(widget_key,),
        help="Switch between light and dark appearance",
    )


def get_current_user(uid):
    """Cache the active user's record in their own session_state to avoid repeated DB round-trips."""
    if not uid:
        return None
    cached = st.session_state.get("_user_cache")
    if cached and cached.get("id") == uid:
        return cached
    record = db.get_user(uid)
    if not record:
        return None
    user_dict = dict(record)
    st.session_state["_user_cache"] = user_dict
    return user_dict


def refresh_current_user():
    st.session_state.pop("_user_cache", None)


def flash(msg):
    st.session_state["flash"] = msg


# ---------------- ui helpers ----------------
def banner(title, sub, eyebrow="TeamUp Workspace"):
    st.html(
        f'<div class="tu-banner">'
        f'<div class="tu-banner-eyebrow">{html.escape(eyebrow)}</div>'
        f'<h2>{html.escape(title)}</h2>'
        f'<p>{html.escape(sub)}</p>'
        f'</div>'
    )


def section(title, sub=""):
    sub_html = f"<p>{html.escape(sub)}</p>" if sub else ""
    st.html(f'<div class="tu-section"><h3>{html.escape(title)}</h3>{sub_html}</div>')


def empty_state(title, text):
    st.html(
        f'<div class="tu-empty">'
        f'<div class="tu-empty-title">{html.escape(title)}</div>'
        f'<div>{html.escape(text)}</div>'
        f'</div>'
    )


def pill_match(pct):
    cls = "hi" if pct >= 70 else "mid" if pct >= 40 else "lo"
    return f'<span class="pill {cls}">{pct}% skill match</span>'


def pill_status(status):
    return f'<span class="pill s-{html.escape(status)}">{html.escape(status)}</span>'


def badges(*items):
    return "".join(f'<span class="badge">{html.escape(str(i))}</span>' for i in items if i)


def split_skills(text):
    seen, out = set(), []
    for s in re.split(r"[,;\n]", text or ""):
        s = s.strip()
        if s and s.lower() not in seen:
            seen.add(s.lower())
            out.append(s)
    return out


def skills_input(label, key, current=""):
    """Pick from standard skills plus a free-text input for additional skills."""
    have = split_skills(current)
    picked = st.multiselect(label, SKILLS, default=[s for s in have if s in SKILLS], key=key)
    other = st.text_input(
        "Other skills (comma separated)",
        value=", ".join(s for s in have if s not in SKILLS),
        key=f"{key}_other",
        placeholder="e.g. Flutter, Figma",
    )
    return ", ".join(split_skills(", ".join(picked) + "," + other))


def clean_phone(p):
    d = re.sub(r"\D", "", p or "")
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    return d if re.fullmatch(r"[6-9]\d{9}", d) else None


def valid_email(e):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", e or ""))


def errors_or(errs):
    """Show validation errors; return True if there are none."""
    if errs:
        st.error("Please fix the following:\n\n" + "\n".join(f"- {e}" for e in errs))
        return False
    return True


def match(req, have):
    r = {s.lower() for s in split_skills(req)}
    h = {s.lower() for s in split_skills(have)}
    return round(100 * len(r & h) / len(r)) if r else 0


def chips(req, have):
    h = {s.lower() for s in split_skills(have)}
    return "".join(
        f'<span class="chip {"have" if s.lower() in h else ""}">{html.escape(s)}</span>'
        for s in split_skills(req)
    )


def nice(d):
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return d


@st.cache_data(max_entries=120, ttl=3600, show_spinner=False)
def thumb(data: bytes) -> bytes:
    from PIL import Image

    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((420, 280))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=82)
    return buf.getvalue()


@st.dialog("Photo preview", width="large")
def show_full_photo(data, title):
    """Display the original uploaded photo without cropping, with an explicit Close button."""
    st.image(bytes(data), caption=title, alt=f"Full photo for {title}", width="stretch")
    if st.button("Close", key="close_full_photo", icon=":material/close:", width="stretch"):
        st.rerun()


def photo_block(data, key, title="Image"):
    """Show a clean thumbnail without hover toolbar and open the full image in a dialog."""
    if data:
        raw = bytes(data)
        st.image(thumb(raw), alt=f"Thumbnail for {title}", width="stretch")
        if st.button("View Full Photo", key=f"{key}_view", icon=":material/zoom_in:", width="stretch"):
            show_full_photo(raw, title)
    else:
        bg = AVATAR_COLORS[sum(map(ord, title)) % len(AVATAR_COLORS)]
        st.html(f'<div class="ph" style="background:{bg}">{html.escape(title[:1].upper())}</div>')


def upload_box(key):
    f = st.file_uploader(
        "Photo (optional)",
        type=["png", "jpg", "jpeg", "webp"],
        key=key,
        help="Automatically resized for fast loading. Full photo can be previewed anytime.",
    )
    return db.compress(f)


def paginate_items(items, state_key, page_size=8):
    """Slice a list into pages and render compact Previous/Next controls when needed."""
    total = len(items)
    if total <= page_size:
        return items
    max_page = max(0, (total - 1) // page_size)
    current = min(st.session_state.get(state_key, 0), max_page)
    start = current * page_size
    sliced = items[start : start + page_size]

    c1, c2, c3 = st.columns([1, 2, 1])
    with c1:
        if st.button("Previous", key=f"{state_key}_prev", disabled=current <= 0, icon=":material/chevron_left:", width="stretch"):
            st.session_state[state_key] = current - 1
            st.rerun()
    with c2:
        st.caption(f"Page {current + 1} of {max_page + 1} ({total} total)")
    with c3:
        if st.button("Next", key=f"{state_key}_next", disabled=current >= max_page, icon=":material/chevron_right:", width="stretch"):
            st.session_state[state_key] = current + 1
            st.rerun()
    return sliced


# ---------------- cards ----------------
def event_card(e, user=None, key="e"):
    with st.container(border=True, key=f"card_{key}_{e['id']}"):
        c1, c2 = st.columns([1, 3])
        with c1:
            photo_block(e["photo"], f"{key}_ph{e['id']}", e["title"])
        with c2:
            st.markdown(f"#### {e['title']}")
            st.html(badges(e["category"] or "Event", nice(e["date"]), e["venue"]))
            st.write(e["info"])
            if e["link"]:
                st.markdown(f"[Open registration link]({e['link']})")
            if user and user["role"] == "leader" and e["status"] == "posted":
                if st.button("Remove event", key=f"{key}_rm{e['id']}", icon=":material/delete:"):
                    db.set_event_status(e["id"], "deleted")
                    public_events.clear()
                    flash("Event removed.")
                    st.rerun()


def group_card(g, user, key="g"):
    my_status = g["my_status"] if "my_status" in g.keys() else None
    with st.container(border=True, key=f"card_{key}_{g['id']}"):
        c1, c2 = st.columns([1, 3])
        with c1:
            photo_block(g["photo"], f"{key}_ph{g['id']}", g["title"])
        with c2:
            st.markdown(f"#### {g['title']}")
            st.html(
                badges(g["kind"] or "Project", f"{g['members']}/{g['size']} members")
                + pill_match(match(g["skills"], user["skills"]))
                + f'<div class="by">Led by {html.escape(g["owner_name"])}</div>'
            )
            st.write(g["info"])
            st.html(chips(g["skills"], user["skills"]))
            st.caption("Green chips indicate skills that match your profile.")
        if my_status:
            if my_status == "Accepted":
                st.success(f"Accepted. Contact {g['owner_name']}: {g['phone']}", icon=":material/check_circle:")
            elif my_status == "Rejected":
                st.error("Your application was not accepted.", icon=":material/cancel:")
            else:
                st.info("Application sent. Waiting for the group leader.", icon=":material/schedule:")
        elif g["members"] >= g["size"]:
            st.warning("This team is currently full.", icon=":material/group:")
        else:
            with st.expander("Apply to join", icon=":material/send:"):
                apply_form(g, user, key)


def apply_form(g, user, key):
    with st.form(f"{key}_apply{g['id']}"):
        name = st.text_input("Full name *", value=user["name"])
        phone = st.text_input("Contact number *", placeholder="10-digit mobile number")
        c1, c2 = st.columns(2)
        yr = user["year"] if user["year"] in YEARS else YEARS[0]
        year = c1.selectbox("Year *", YEARS, index=YEARS.index(yr))
        branch = c2.text_input("Branch / department *", value=user["branch"] or "", placeholder="e.g. CSE")
        skills = skills_input("Your skills *", f"{key}_as{g['id']}", user["skills"])
        msg = st.text_area(
            "Why do you want to join? * (20 to 300 characters)",
            max_chars=300,
            placeholder="Describe what you can contribute and your availability.",
        )
        if st.form_submit_button("Send application", type="primary", width="stretch"):
            errs = []
            if len(name.strip()) < 2:
                errs.append("Enter your full name.")
            if not clean_phone(phone):
                errs.append("Enter a valid 10-digit mobile number.")
            if not branch.strip():
                errs.append("Enter your branch.")
            if not split_skills(skills):
                errs.append("Add at least one skill.")
            if len(msg.strip()) < 20:
                errs.append("Tell the leader a bit more (at least 20 characters).")
            if errors_or(errs):
                with st.spinner("Sending your application..."):
                    sent = db.apply(
                        g["id"], user["id"], name.strip(), clean_phone(phone),
                        year, branch.strip(), skills, msg.strip(),
                    )
                if sent:
                    flash("Application sent successfully.")
                    st.rerun()
                else:
                    st.error("You have already applied to this group.")


# ---------------- logged-out pages ----------------
def landing():
    with st.container(key="teamup_landing_top"):
        top_left, top_right = st.columns([6, 1.4])
        with top_left:
            st.html('<div style="display:flex;align-items:center;gap:0.55rem;"><span class="brand-mark">T</span><strong style="font-size:1.15rem;">TeamUp</strong></div>')
        with top_right:
            theme_toggle("landing_dark_mode")

    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.html(
            '<div class="tu-hero">'
            '<span class="tu-eyebrow">University Collaboration Platform</span>'
            '<h1>Build the <span class="tu-accent">right team</span>, faster.</h1>'
            '<p>Discover campus events, showcase your skills, and connect with classmates building projects, hackathons, and research teams.</p>'
            '<div class="tu-preview-card">'
            '<b>Smart Attendance App</b> <small>· 3 of 4 members</small><br><br>'
            '<span class="chip have">Python</span><span class="chip have">SQL</span><span class="chip">UI/UX Design needed</span>'
            '</div></div>'
        )
    with right:
        with st.container(border=True, key="card_auth"):
            t_login, t_signup = st.tabs(["Log in", "Create account"])
            with t_login:
                st.caption("Sign in with your student or team leader account.")
                with st.form("login"):
                    email = st.text_input("Email", placeholder="you@college.edu")
                    pw = st.text_input("Password", type="password")
                    if st.form_submit_button("Log in", type="primary", width="stretch"):
                        uid = db.login(email.strip(), pw)
                        if uid:
                            st.session_state.pop("page", None)
                            st.session_state.pop("_user_cache", None)
                            st.session_state["uid"] = uid
                            st.rerun()
                        st.error("Invalid email or password.")
            with t_signup:
                signup_form()

    section("Platform capabilities", "Everything students and event leaders need in one workspace")
    f = st.columns(3)
    features = [
        ("Skill matching", "Automatically see how well your skills fit each group and which roles are still open."),
        ("Campus events", "Browse verified hackathons, workshops, and competitions posted by campus leaders."),
        ("Streamlined applications", "Apply in under a minute and track acceptance status without messy spreadsheets."),
    ]
    for col, (heading, desc) in zip(f, features):
        col.html(f'<div class="tu-feat"><h4>{html.escape(heading)}</h4><p>{html.escape(desc)}</p></div>')

    section("How it works")
    s = st.columns(3)
    steps = [
        (1, "List your skills", "Add technical and non-technical strengths to your profile."),
        (2, "Create or join a group", "Start a project team or browse groups looking for your skill set."),
        (3, "Collaborate", "Leaders review applications and share contact details with accepted members."),
    ]
    for col, (num, heading, desc) in zip(s, steps):
        col.html(
            f'<div class="tu-step">'
            f'<div class="tu-step-num">{num}</div>'
            f'<div><div class="tu-step-title">{html.escape(heading)}</div>'
            f'<div class="tu-step-desc">{html.escape(desc)}</div></div></div>'
        )

    section("Upcoming events", "Open to all students")
    evs = public_events()[:3]
    for e in evs:
        event_card(e, key="land")
    if not evs:
        empty_state("No upcoming events", "Check back soon for new campus events.")
    st.html('<div class="tu-foot">TeamUp · University Skill & Team Matching Platform</div>')


def signup_form():
    with st.form("signup"):
        name = st.text_input("Full name *")
        email = st.text_input("Email *", placeholder="you@college.edu")
        c1, c2 = st.columns(2)
        pw = c1.text_input("Password * (6+ chars)", type="password")
        pw2 = c2.text_input("Confirm password *", type="password")
        c3, c4 = st.columns(2)
        year = c3.selectbox("Year *", YEARS)
        branch = c4.text_input("Branch / department *", placeholder="e.g. CSE")
        skills = skills_input("Your skills *", "su_skills")
        is_leader = st.checkbox(
            "Register as a team leader",
            value=st.query_params.get("leader") == "1",
        )
        code = (
            st.text_input(
                "Leader access code *",
                type="password",
                help="Required only for team leader registration",
            )
            if is_leader
            else ""
        )
        if st.form_submit_button("Create account", type="primary", width="stretch"):
            errs = []
            if len(name.strip()) < 2:
                errs.append("Enter your full name.")
            if not valid_email(email.strip()):
                errs.append("Enter a valid email address.")
            if len(pw) < 6:
                errs.append("Password needs at least 6 characters.")
            if pw != pw2:
                errs.append("Passwords do not match.")
            if not branch.strip():
                errs.append("Enter your branch.")
            if not split_skills(skills):
                errs.append("Add at least one skill.")
            if is_leader and not db.LEADER_CODE:
                errs.append("Leader registration is not configured yet. Set LEADER_CODE in Streamlit Secrets.")
            elif is_leader and code != db.LEADER_CODE:
                errs.append("Leader access code is incorrect.")
            if errors_or(errs):
                uid = db.create_user(
                    name.strip(), email.strip(), pw,
                    "leader" if is_leader else "student",
                    year, branch.strip(), skills,
                )
                if uid:
                    st.session_state.pop("page", None)
                    st.session_state.pop("_user_cache", None)
                    st.session_state["uid"] = uid
                    st.rerun()
                st.error("An account with that email already exists. Please log in instead.")


# ---------------- student pages ----------------
def student_dashboard(u):
    subtitle_parts = [p for p in (u.get("year"), u.get("branch")) if p]
    subtitle = " · ".join(subtitle_parts) if subtitle_parts else "Student workspace"
    banner(f"Welcome back, {u['name']}", f"{subtitle} — manage your teams, applications, and campus events.", "Student Dashboard")

    mine = db.my_groups(u["id"])
    sent = db.my_apps(u["id"])
    evs = public_events()

    m = st.columns(4)
    m[0].metric("My groups", len(mine))
    m[1].metric("Pending reviews", sum(g["pending"] for g in mine))
    m[2].metric("Applications sent", len(sent))
    m[3].metric("Upcoming events", len(evs))

    section("Quick actions")
    q1, q2, q3, q4 = st.columns(4)
    q1.button("Explore events", on_click=go, args=("Explore events",), icon=":material/event:", type="primary", width="stretch")
    q2.button("My groups", on_click=go, args=("My groups",), icon=":material/groups:", width="stretch")
    q3.button("Create group", on_click=go, args=("Create group",), icon=":material/add_circle:", width="stretch")
    q4.button("Join groups", on_click=go, args=("Join groups",), icon=":material/search:", width="stretch")

    col_left, col_right = st.columns([1.3, 1], gap="medium")
    with col_left:
        section("Application status", "Track your recent team applications")
        if sent:
            for a in sent[:4]:
                with st.container(border=True, key=f"card_dash_app_{a['id']}"):
                    top_a, top_b = st.columns([3, 1])
                    with top_a:
                        st.markdown(f"**{a['title']}**")
                        st.caption(f"Led by {a['owner_name']}")
                    with top_b:
                        st.html(pill_status(a["status"]))
                    if a["status"] == "Accepted":
                        st.success(f"Contact {a['owner_name']}: {a['group_phone']}", icon=":material/call:")
            if len(sent) > 4:
                st.button("View all applications", on_click=go, args=("Applications",), icon=":material/arrow_forward:", width="stretch")
        else:
            empty_state("No applications yet", "Browse open groups to apply with your skills.")

    with col_right:
        section("Profile & skills")
        with st.container(border=True, key="card_dash_profile"):
            st.markdown(f"**{u['name']}**")
            st.caption(f"{u.get('email', '')}")
            st.caption(f"Year: {u.get('year') or 'Not set'} · Branch: {u.get('branch') or 'Not set'}")
            if u.get("skills"):
                st.html(chips(u["skills"], u["skills"]))
            else:
                st.caption("No skills added yet.")
            st.button("Edit profile & skills", on_click=go, args=("Profile",), icon=":material/edit:", width="stretch")

    section("Upcoming events", "Latest campus opportunities")
    if evs:
        for e in evs[:2]:
            event_card(e, key="dash_ev")
        if len(evs) > 2:
            st.button("View all events", on_click=go, args=("Explore events",), icon=":material/event:", width="stretch")
    else:
        empty_state("No upcoming events", "Events posted by campus leaders will appear here.")

    section("Recommended groups", "Sorted by how closely your skills match")
    groups = sorted(db.open_groups(u["id"]), key=lambda g: -match(g["skills"], u["skills"]))[:3]
    for g in groups:
        group_card(g, u, key="dash")
    if not groups:
        empty_state("No open groups yet", "Create the first group to start collaborating.")


def student_events(u):
    st.title("Explore events")
    st.caption("Discover campus hackathons, workshops, and competitions.")

    evs = public_events()
    f1, f2 = st.columns([2, 1])
    search_q = f1.text_input("Search events", placeholder="Search by title, venue, or details...", key="ev_search")
    cat_filter = f2.selectbox("Category", ["All"] + EVENT_KINDS, key="ev_cat")

    filtered = evs
    if search_q.strip():
        q = search_q.strip().lower()
        filtered = [
            e for e in filtered
            if q in (e["title"] or "").lower() or q in (e["venue"] or "").lower() or q in (e["info"] or "").lower()
        ]
    if cat_filter != "All":
        filtered = [e for e in filtered if (e["category"] or "") == cat_filter]

    for e in paginate_items(filtered, "_ev_page", page_size=8):
        event_card(e, key="ev")
    if not filtered:
        empty_state("No matching events", "Try clearing your search or check back later.")

    section("Suggest an event")
    with st.expander("Know about an upcoming event? Request a leader to publish it", icon=":material/add_circle:"):
        event_form(u, "request")


def event_form(u, mode):
    with st.form(f"event_{mode}"):
        title = st.text_input("Event name *")
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Category *", EVENT_KINDS)
        day = c2.date_input("Date *", min_value=date.today())
        venue = st.text_input("Venue *", placeholder="Room, building, or online link")
        info = st.text_area("Details * (20 to 500 characters)", max_chars=500)
        link = st.text_input("Registration link (optional)", placeholder="https://")
        photo = upload_box(f"evp_{mode}")
        if st.form_submit_button("Publish event" if mode == "post" else "Submit request", type="primary", width="stretch"):
            errs = []
            if len(title.strip()) < 4:
                errs.append("Event name needs at least 4 characters.")
            if not venue.strip():
                errs.append("Enter the venue.")
            if len(info.strip()) < 20:
                errs.append("Add a few more details (at least 20 characters).")
            if link.strip() and not re.match(r"https?://\S+$", link.strip()):
                errs.append("The link must start with http:// or https://")
            if errors_or(errs):
                with st.spinner("Publishing event..." if mode == "post" else "Sending request..."):
                    db.add_event(
                        title.strip(), kind, day.isoformat(), venue.strip(),
                        info.strip(), link.strip(), photo,
                        "posted" if mode == "post" else "requested",
                        None if mode == "post" else u["id"],
                    )
                    if mode == "post":
                        public_events.clear()
                if mode == "post":
                    flash("Event published successfully.")
                    go("Events")
                else:
                    flash("Event request sent to the campus leader.")
                    go("Explore events")
                st.rerun()


def create_group_page(u):
    st.title("Create a group")
    st.caption("Start a project or competition team and specify the skills you need.")
    with st.form("create_group"):
        title = st.text_input("Group or project name *")
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Category *", GROUP_KINDS)
        size = c2.slider("Total team size (including you) *", 2, 8, 4)
        info = st.text_area(
            "About the project * (20 to 500 characters)",
            max_chars=500,
            placeholder="Describe what you are building and what each member will work on.",
        )
        skills = skills_input("Skills required *", "cg_skills")
        phone = st.text_input(
            "Your contact number *",
            placeholder="10-digit mobile number",
            help="Shared only with students you accept into the group.",
        )
        photo = upload_box("cg_photo")
        if st.form_submit_button("Create group", type="primary", width="stretch"):
            errs = []
            if len(title.strip()) < 4:
                errs.append("Group name needs at least 4 characters.")
            if len(info.strip()) < 20:
                errs.append("Add a few more details (at least 20 characters).")
            if not split_skills(skills):
                errs.append("Add at least one required skill.")
            if not clean_phone(phone):
                errs.append("Enter a valid 10-digit mobile number.")
            if errors_or(errs):
                with st.spinner("Creating your group..."):
                    db.create_group(u["id"], title.strip(), kind, info.strip(), skills, size, clean_phone(phone), photo)
                flash("Group created. You can manage applications under My groups.")
                go("My groups")
                st.rerun()


def join_page(u):
    st.title("Join a group")
    st.caption("Search open student teams and apply with your skills.")
    q = st.text_input("Search by group name, category, or skill", placeholder="e.g. Python, Hackathon")
    groups = db.open_groups(u["id"], search=q)
    groups.sort(key=lambda g: -match(g["skills"], u["skills"]))
    for g in paginate_items(groups, "_join_page", page_size=8):
        group_card(g, u, key="join")
    if not groups:
        empty_state("No matching groups", "Try a different keyword or create your own group.")


def applications_page(u):
    st.title("My applications")
    st.caption("Track the status of every group application you have submitted.")
    sent = db.my_apps(u["id"])
    if not sent:
        empty_state("No applications yet", "Explore open groups and apply to teams that match your skills.")
        st.button("Find a group", on_click=go, args=("Join groups",), icon=":material/search:", type="primary")
        return

    for a in paginate_items(sent, "_apps_page", page_size=10):
        with st.container(border=True, key=f"card_myapp_{a['id']}"):
            c1, c2 = st.columns([3, 1])
            with c1:
                st.markdown(f"#### {a['title']}")
                st.caption(f"Led by {a['owner_name']} · Submitted {a['created'][:10] if a.get('created') else ''}")
                if a.get("skills"):
                    st.html(chips(a["skills"], a["skills"]))
                if a.get("message"):
                    st.write(a["message"])
            with c2:
                st.html(pill_status(a["status"]))
            if a["status"] == "Accepted":
                st.success(f"Accepted! Contact {a['owner_name']}: {a['group_phone']}", icon=":material/call:")
            elif a["status"] == "Rejected":
                st.caption("This application was not accepted.")


def my_groups_page(u):
    st.title("My groups")
    st.caption("Manage your teams, review incoming applications, and track skill coverage.")
    mine = db.my_groups(u["id"])
    if not mine:
        empty_state("No groups created", "Create a group to recruit teammates for your project.")
        st.button("Create group", on_click=go, args=("Create group",), icon=":material/add_circle:", type="primary")
        return

    by_id = {g["id"]: g for g in mine}
    gid = st.selectbox(
        "Select a group",
        list(by_id),
        format_func=lambda i: by_id[i]["title"] + (f" ({by_id[i]['pending']} pending)" if by_id[i]["pending"] else ""),
    )
    g = by_id[gid]
    apps = db.group_apps(gid)
    pend = [a for a in apps if a["status"] == "Pending"]
    team = [a for a in apps if a["status"] == "Accepted"]

    t_over, t_apps, t_team = st.tabs([
        "Overview",
        f"Applications ({len(pend)} pending)",
        f"Team ({g['members']}/{g['size']})",
    ])
    with t_over:
        with st.container(border=True, key=f"card_mg_over_{gid}"):
            c1, c2 = st.columns([1, 3])
            with c1:
                photo_block(g["photo"], f"mg_ph{gid}", g["title"])
            with c2:
                st.caption(f"{g['kind']} · Team size {g['size']}")
                st.write(g["info"])
                have = u["skills"] + "," + ",".join(a["skills"] or "" for a in team)
                st.html("<strong>Skills needed:</strong><br>" + chips(g["skills"], have))
                st.caption("Green chips are covered by current team members.")
                st.progress(min(g["members"] / g["size"], 1.0), text=f"{g['members']} of {g['size']} members")
                if st.button("Delete this group", key=f"del{gid}", icon=":material/delete:"):
                    db.delete_group(gid)
                    flash("Group deleted.")
                    st.rerun()

    with t_apps:
        if not apps:
            empty_state("No applications yet", "Share your group with classmates to receive applications.")
        for label, status in (("Pending review", "Pending"), ("Accepted", "Accepted"), ("Rejected", "Rejected")):
            sel = [a for a in apps if a["status"] == status]
            if not sel:
                continue
            st.subheader(f"{label} ({len(sel)})")
            for a in sel:
                with st.expander(f"{a['name']} · {match(g['skills'], a['skills'])}% skill match", expanded=status == "Pending"):
                    st.write(f"Phone: {a['phone']} · {a['year']}, {a['branch']}")
                    st.html("<strong>Skills:</strong> " + chips(a["skills"], g["skills"]))
                    st.write(a["message"])
                    if status == "Pending":
                        b1, b2, _ = st.columns([1, 1, 2])
                        if b1.button("Accept", key=f"acc{a['id']}", type="primary", icon=":material/check:", width="stretch"):
                            err = db.decide(a["id"], "Accepted")
                            if err:
                                st.error(err)
                            else:
                                flash(f"{a['name']} joined your team.")
                                st.rerun()
                        if b2.button("Reject", key=f"rej{a['id']}", icon=":material/close:", width="stretch"):
                            db.decide(a["id"], "Rejected")
                            flash("Application rejected.")
                            st.rerun()

    with t_team:
        with st.container(border=True, key=f"card_mg_team_{gid}"):
            st.markdown(f"**{u['name']}** (Leader) · {g['phone']}")
            for a in team:
                st.markdown(f"**{a['name']}** · {a['phone']} · {a['year']}, {a['branch']} · {a['skills']}")
            if not team:
                st.caption("No members accepted yet.")


def profile_page(u):
    st.title("Profile & skills")
    st.caption("Keep your academic details and skills up to date for better team matching.")
    with st.form("profile_form"):
        c1, c2 = st.columns(2)
        c1.text_input("Full name", value=u["name"], disabled=True)
        c2.text_input("Email", value=u["email"], disabled=True)
        c3, c4 = st.columns(2)
        yr = u["year"] if u["year"] in YEARS else YEARS[0]
        year = c3.selectbox("Year", YEARS, index=YEARS.index(yr))
        branch = c4.text_input("Branch / department", value=u["branch"] or "", placeholder="e.g. CSE")
        skills = skills_input("My skills", "pf_skills", u["skills"])
        if st.form_submit_button("Save profile", type="primary", width="stretch"):
            if errors_or([] if split_skills(skills) else ["Add at least one skill."]):
                db.update_profile(u["id"], year, branch.strip(), skills)
                refresh_current_user()
                flash("Profile updated successfully.")
                st.rerun()


# ---------------- leader pages ----------------
def leader_dashboard(u):
    banner(f"Welcome, {u['name']}", "Publish campus events, review student requests, and monitor team activity.", "Leader Dashboard")
    stats = db.leader_stats()
    m = st.columns(4)
    m[0].metric("Events posted", stats["posted_events"])
    m[1].metric("Pending requests", stats["requested_events"])
    m[2].metric("Student groups", stats["total_groups"])
    m[3].metric("Students", stats["total_students"])

    section("Quick actions")
    q1, q2, q3 = st.columns(3)
    q1.button("Post an event", on_click=go, args=("Post event",), icon=":material/add_circle:", type="primary", width="stretch")
    q2.button("Review requests", on_click=go, args=("Event requests",), icon=":material/inbox:", width="stretch")
    q3.button("All events", on_click=go, args=("Events",), icon=":material/event:", width="stretch")

    if stats["requested_events"] > 0:
        st.info(
            f"You have {stats['requested_events']} student event request(s) waiting for review.",
            icon=":material/notifications_active:",
        )

    section("Published events", "Manage active campus events")
    evs = public_events()
    if evs:
        for e in evs[:4]:
            event_card(e, u, key="ld")
        if len(evs) > 4:
            st.button("View all events", on_click=go, args=("Events",), icon=":material/event:", width="stretch")
    else:
        empty_state("No events published", "Post your first campus event to get started.")

    section("Student groups overview", "Active teams and pending applications across campus")
    groups = db.all_groups_overview(limit=8)
    if groups:
        for g in groups:
            with st.container(border=True, key=f"card_ld_grp_{g['id']}"):
                c1, c2 = st.columns([3, 1])
                with c1:
                    st.markdown(f"**{g['title']}**")
                    st.caption(f"{g['kind'] or 'Project'} · Led by {g['owner_name']}")
                with c2:
                    st.html(
                        badges(f"{g['members']}/{g['size']} members")
                        + (pill_status("Pending") if g["pending"] else "")
                    )
    else:
        empty_state("No student groups yet", "Student-created groups will appear here.")


def leader_events(u):
    st.title("All events")
    st.caption("View and manage all published campus events.")
    evs = public_events()
    for e in paginate_items(evs, "_le_page", page_size=8):
        event_card(e, u, key="le")
    if not evs:
        empty_state("No events published", "Use Post event to publish a new event.")


def leader_requests(u):
    st.title("Event requests")
    st.caption("Review event submissions from students and publish or decline them.")
    reqs = db.events("requested")
    for e in reqs:
        with st.container(border=True, key=f"card_rq_{e['id']}"):
            c1, c2 = st.columns([1, 3])
            with c1:
                photo_block(e["photo"], f"rq_ph{e['id']}", e["title"])
            with c2:
                st.markdown(f"#### {e['title']}")
                st.html(badges(e["category"] or "Event", nice(e["date"]), e["venue"]))
                st.caption(f"Requested by {e['requester'] or 'Student'}")
                st.write(e["info"])
                b1, b2, _ = st.columns([1, 1, 2])
                if b1.button("Publish", key=f"rqp{e['id']}", type="primary", icon=":material/check:", width="stretch"):
                    db.set_event_status(e["id"], "posted")
                    public_events.clear()
                    flash("Event published.")
                    st.rerun()
                if b2.button("Reject", key=f"rqr{e['id']}", icon=":material/close:", width="stretch"):
                    db.set_event_status(e["id"], "deleted")
                    public_events.clear()
                    flash("Request rejected.")
                    st.rerun()
    if not reqs:
        empty_state("No pending requests", "All student event requests have been reviewed.")


# ---------------- router ----------------
def set_page(p):
    """Navigate to a valid page, record history for Back, and close mobile menu."""
    if p not in pages:
        return
    current = st.session_state.get("page", "Dashboard")
    if p != current:
        history = st.session_state.setdefault("_page_history", [])
        history.append(current)
        st.session_state["_page_history"] = history[-30:]
        st.session_state["page"] = p
    st.session_state["_mobile_menu_open"] = False


def go(p):
    set_page(p)


def go_back():
    history = st.session_state.get("_page_history", [])
    current = st.session_state.get("page", "Dashboard")
    while history and history[-1] == current:
        history.pop()
    destination = history.pop() if history else "Dashboard"
    st.session_state["_page_history"] = history
    st.session_state["page"] = destination
    st.session_state["_mobile_menu_open"] = False


def toggle_mobile_menu():
    st.session_state["_mobile_menu_open"] = not st.session_state.get("_mobile_menu_open", False)


def logout():
    for key in list(st.session_state.keys()):
        if key != "dark_mode":
            st.session_state.pop(key, None)


uid = st.session_state.get("uid")
user = get_current_user(uid)
if not user:
    st.session_state.pop("uid", None)
    st.session_state.pop("page", None)
    st.session_state.pop("_page_history", None)
    st.session_state.pop("_user_cache", None)
    landing()
    st.stop()

if user["role"] == "leader":
    pages = {
        "Dashboard": leader_dashboard,
        "Events": leader_events,
        "Post event": lambda u: (st.title("Post an event"), st.caption("Publish a new campus event for all students."), event_form(u, "post")),
        "Event requests": leader_requests,
        "Profile": profile_page,
    }
else:
    pages = {
        "Dashboard": student_dashboard,
        "Explore events": student_events,
        "Create group": create_group_page,
        "Join groups": join_page,
        "My groups": my_groups_page,
        "Applications": applications_page,
        "Profile": profile_page,
    }

ICONS = {
    "Dashboard": ":material/home:",
    "Events": ":material/event:",
    "Explore events": ":material/event:",
    "Post event": ":material/add_circle:",
    "Event requests": ":material/inbox:",
    "Create group": ":material/add_circle:",
    "Join groups": ":material/search:",
    "My groups": ":material/groups:",
    "Applications": ":material/assignment:",
    "Profile": ":material/person:",
}

choice = st.session_state.get("page", "Dashboard")
if choice not in pages:
    choice = "Dashboard"
    st.session_state["page"] = choice

history = st.session_state.get("_page_history", [])
can_go_back = bool(history) or choice != "Dashboard"

# Persistent top navigation bar: always accessible on mobile (360px-430px), tablet, and desktop.
with st.container(key="teamup_top_nav"):
    nav_back, nav_home, nav_menu, nav_logout = st.columns([1, 1, 1, 1])
    with nav_back:
        st.button("Back", key="top_back", icon=":material/arrow_back:", on_click=go_back, disabled=not can_go_back, width="stretch")
    with nav_home:
        st.button("Home", key="top_home", icon=":material/home:", on_click=go, args=("Dashboard",), width="stretch")
    with nav_menu:
        st.button("Menu", key="top_menu", icon=":material/menu:", on_click=toggle_mobile_menu, width="stretch")
    with nav_logout:
        st.button("Log out", key="top_logout", icon=":material/logout:", on_click=logout, width="stretch")

if st.session_state.get("_mobile_menu_open", False):
    with st.container(key="mobile_menu_drawer"):
        st.caption(f"Signed in as {user['name']} ({user['role'].title()})")
        nav_cols = st.columns(2)
        for index, p in enumerate(pages):
            with nav_cols[index % 2]:
                st.button(
                    p,
                    key=f"mob_nav_{p}",
                    icon=ICONS[p],
                    type="primary" if p == choice else "secondary",
                    width="stretch",
                    on_click=set_page,
                    args=(p,),
                )
        theme_toggle("mobile_dark_mode")

with st.sidebar:
    st.html(
        '<div class="brand-wrap">'
        '<span class="brand-mark">T</span>'
        '<div><div class="brand">TeamUp</div><div class="brand-sub">Campus Teams</div></div>'
        '</div>'
    )
    st.html(
        f'<div class="me-card"><span class="av">{html.escape(user["name"][:1].upper())}</span>'
        f'<div><div class="me-name">{html.escape(user["name"])}</div>'
        f'<div class="me-role">{html.escape(user["role"].title())}</div></div></div>'
    )
    theme_toggle("sidebar_dark_mode")
    st.space("small")
    for p in pages:
        st.button(
            p,
            key=f"nav_{p}",
            icon=ICONS[p],
            width="stretch",
            type="primary" if p == choice else "secondary",
            on_click=set_page,
            args=(p,),
        )
    st.space("medium")
    st.button("Log out", key="sidebar_logout", icon=":material/logout:", width="stretch", on_click=logout)

if msg := st.session_state.pop("flash", None):
    st.success(msg, icon=":material/check_circle:")

pages[choice](user)
