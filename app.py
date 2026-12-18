"""TeamUp: Student Skill and Team Matching Platform (Streamlit + SQLite)."""
import html
import io
import re
from datetime import date, datetime

import streamlit as st

import db

st.set_page_config(page_title="TeamUp", page_icon="🤝", layout="wide", initial_sidebar_state="expanded")


@st.cache_resource
def _setup():
    db.init()
    return True


with st.spinner("Connecting to TeamUp database..."):
    _setup()


@st.cache_data(ttl=20, show_spinner=False)
def public_events(limit=60, offset=0):
    """Cache bounded, public event pages; never cache private user records."""
    result = []
    for record in db.events("posted", limit=limit, offset=offset):
        item = dict(record)
        for field, value in tuple(item.items()):
            if isinstance(value, memoryview):
                item[field] = value.tobytes()
        result.append(item)
    return result


SKILLS = ["Python", "Java", "C/C++", "JavaScript", "HTML/CSS", "React", "SQL", "Machine Learning",
          "Data Analysis", "UI/UX Design", "Graphic Design", "Video Editing", "Presentation",
          "Public Speaking", "Content Writing", "Project Management", "Electronics/IoT", "Research"]
YEARS = ["1st year", "2nd year", "3rd year", "4th year"]
GROUP_KINDS = ["Mini-project", "Hackathon", "Competition", "Research / Paper", "Startup idea", "Other"]
EVENT_KINDS = ["Hackathon", "Competition", "Workshop", "Seminar", "Cultural / Fest", "Other"]

from pathlib import Path

# Theme preference is stored per browser session and survives Streamlit reruns.
st.session_state.setdefault("dark_mode", False)
_theme_css = (Path(__file__).parent / "style.css").read_text()
if st.session_state["dark_mode"]:
    _theme_css += "\n" + (Path(__file__).parent / "dark_theme.css").read_text()
st.markdown("<style>" + _theme_css + "</style>", unsafe_allow_html=True)


# ---------------- helpers ----------------
def flash(msg):
    st.session_state["flash"] = msg


def banner(title, sub):
    st.markdown(f'<div class="banner"><h2>{html.escape(title)}</h2><p>{html.escape(sub)}</p></div>', unsafe_allow_html=True)


def section(title, sub=""):
    st.markdown(f'<div class="section"><h2>{html.escape(title)}</h2><p>{html.escape(sub)}</p></div>', unsafe_allow_html=True)


def empty(emoji, text):
    st.markdown(f'<div class="empty"><div class="e">{emoji}</div>{html.escape(text)}</div>', unsafe_allow_html=True)


def pill_match(pct):
    cls = "hi" if pct >= 70 else "mid" if pct >= 40 else "lo"
    return f'<span class="pill {cls}">{pct}% match</span>'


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
    """Pick from a list, plus a box for any other skills. Returns a comma-separated string."""
    have = split_skills(current)
    picked = st.multiselect(label, SKILLS, default=[s for s in have if s in SKILLS], key=key)
    other = st.text_input("Other skills (comma separated)", value=", ".join(s for s in have if s not in SKILLS),
                          key=key + "_other", placeholder="e.g. Flutter, Figma")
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
        st.error("Please fix these:\n\n" + "\n".join(f"- {e}" for e in errs))
        return False
    return True


def match(req, have):
    r = {s.lower() for s in split_skills(req)}
    h = {s.lower() for s in split_skills(have)}
    return round(100 * len(r & h) / len(r)) if r else 0


def chips(req, have):
    h = {s.lower() for s in split_skills(have)}
    return "".join(f'<span class="chip {"have" if s.lower() in h else ""}">{html.escape(s)}</span>'
                   for s in split_skills(req))


def nice(d):
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return d


@st.cache_data(show_spinner=False)
def thumb(data: bytes) -> bytes:
    from PIL import Image
    img = Image.open(io.BytesIO(data)).convert("RGB")
    img.thumbnail((360, 240))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=80)
    return buf.getvalue()


@st.cache_data(show_spinner=False)
def photo_size(data: bytes):
    from PIL import Image
    return Image.open(io.BytesIO(data)).size


@st.dialog("Photo preview", width="large")
def show_full_photo(data, title):
    """Show the original uploaded photo without cropping it; dialog also has a close action."""
    st.image(bytes(data), caption=title, use_container_width=True, output_format="auto")
    if st.button("Close", key="close_full_photo", use_container_width=True):
        st.rerun()


def photo_block(data, key, title="?"):
    """Show a clean thumbnail and open the original image in a large preview dialog."""
    if data:
        data = bytes(data)
        st.image(thumb(data), use_container_width=True, output_format="JPEG")
        if st.button("View Full Photo", key=f"{key}_view", use_container_width=True):
            show_full_photo(data, title)
    else:
        st.markdown(f'<div class="ph">{html.escape(title[:1].upper())}</div>', unsafe_allow_html=True)


def upload_box(key):
    f = st.file_uploader("Photo (optional)", type=["png", "jpg", "jpeg", "webp"], key=key,
                         help="The original uploaded image is stored and can be viewed at full resolution.")
    if f is None:
        return None
    try:
        from PIL import Image
        payload = f.getvalue()
        with Image.open(io.BytesIO(payload)) as image:
            image.verify()
        return payload
    except Exception:
        st.error("That image could not be read. Please upload a valid PNG, JPG or WebP image.")
        return None


# ---------------- cards ----------------
def event_card(e, user=None, key="e"):
    with st.container(border=True, key=f"card_{key}_{e['id']}"):
        c1, c2 = st.columns([1, 3])
        with c1:
            photo_block(e["photo"], f"{key}_ph{e['id']}", e["title"])
        with c2:
            st.markdown(f"#### {e['title']}")
            st.markdown(badges(e["category"] or "Event", "📅 " + nice(e["date"]), "📍 " + e["venue"]), unsafe_allow_html=True)
            st.write(e["info"])
            if e["link"]:
                st.markdown(f"[Registration link ↗]({e['link']})")
            if user and user["role"] == "leader" and e["status"] == "posted":
                if st.button("Remove event", key=f"{key}_rm{e['id']}"):
                    db.set_event_status(e["id"], "deleted")
                    public_events.clear()
                    flash("Event removed.")
                    st.rerun()


def group_card(g, user, key="g"):
    my_status = g["my_status"] if "my_status" in g.keys() else None
    my = {"status": my_status} if my_status else None
    with st.container(border=True, key=f"card_{key}_{g['id']}"):
        c1, c2 = st.columns([1, 3])
        with c1:
            photo_block(g["photo"], f"{key}_ph{g['id']}", g["title"])
        with c2:
            st.markdown(f"#### {g['title']}")
            st.markdown(badges(g["kind"] or "Project", f"👥 {g['members']}/{g['size']}") +
                        pill_match(match(g["skills"], user["skills"])) +
                        f'<div class="by">Led by {html.escape(g["owner_name"])}</div>', unsafe_allow_html=True)
            st.write(g["info"])
            st.markdown(chips(g["skills"], user["skills"]), unsafe_allow_html=True)
            st.caption("Green skills are ones you already have.")
        if my:
            if my["status"] == "Accepted":
                st.success(f"Accepted! Contact {g['owner_name']}: {g['phone']}")
            elif my["status"] == "Rejected":
                st.error("Your application was not accepted.")
            else:
                st.info("Application sent. Waiting for the group leader.")
        elif g["members"] >= g["size"]:
            st.warning("This team is full.")
        else:
            with st.expander("Apply to join"):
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
        msg = st.text_area("Why do you want to join? * (20 to 300 characters)", max_chars=300,
                           placeholder="What can you contribute? How much time can you give?")
        if st.form_submit_button("Send application", type="primary"):
            errs = []
            if len(name.strip()) < 2: errs.append("Enter your full name.")
            if not clean_phone(phone): errs.append("Enter a valid 10-digit mobile number.")
            if not branch.strip(): errs.append("Enter your branch.")
            if not split_skills(skills): errs.append("Add at least one skill.")
            if len(msg.strip()) < 20: errs.append("Tell the leader a bit more (at least 20 characters).")
            if errors_or(errs):
                with st.spinner("Sending your application..."):
                    sent = db.apply(g["id"], user["id"], name.strip(), clean_phone(phone), year, branch.strip(),
                                    skills, msg.strip())
                if sent:
                    flash("Success! Your application has been sent.")
                    go("Join groups")
                    st.rerun()
                else:
                    st.error("You have already applied to this group.")


# ---------------- logged-out pages ----------------
def landing():
    # Keep the appearance control visible before login as well.
    _spacer, _theme_col = st.columns([8, 1])
    with _theme_col:
        st.toggle("Dark mode", key="dark_mode", help="Switch between light and dark appearance")
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        st.markdown("""<div class="hero"><span class="eyebrow">✨ Built for college teams</span>
<h1>Build the <span class="grad">right team</span>, faster.</h1>
<p>Discover campus events, show what you are great at, and join classmates who need exactly your skills.</p>
<div class="mini"><b>Smart Attendance App</b> <small>· 3 of 4 members</small><br>
<span class="chip have">Python</span><span class="chip have">SQL</span><span class="chip">Designer needed</span></div></div>""",
                    unsafe_allow_html=True)
    with right:
        with st.container(border=True, key="card_auth"):
            t_login, t_signup = st.tabs(["Log in", "Sign up"])
            with t_login:
                st.caption("Students and registered team leaders can use the same login form.")
                with st.form("login"):
                    email = st.text_input("Email")
                    pw = st.text_input("Password", type="password")
                    if st.form_submit_button("Log in", type="primary", use_container_width=True):
                        uid = db.login(email.strip(), pw)
                        if uid:
                            st.session_state.pop("page", None)
                            st.session_state.pop("_page_history", None)
                            st.session_state["uid"] = uid
                            st.rerun()
                        st.error("Wrong email or password.")
            with t_signup:
                signup_form()
    section("Everything your project team needs")
    f = st.columns(3)
    for col, (ic, h, p) in zip(f, [("🎯", "Skill matching", "See exactly how well your skills fit each team, and which skills a team is missing."),
                                  ("📣", "Campus events", "Hackathons, workshops and contests in one place, posted by your event leader."),
                                  ("🤝", "Simple applications", "Apply in a minute. Leaders review everything in one tidy place.")]):
        col.markdown(f'<div class="feat"><div class="ic">{ic}</div><h4>{h}</h4><p>{p}</p></div>', unsafe_allow_html=True)
    section("How it works")
    s = st.columns(3)
    for col, (n, h, p) in zip(s, [(1, "List your skills", "Technical and non-technical skills both count."),
                                 (2, "Create or find a group", "Pick a team that needs what you know."),
                                 (3, "Apply and connect", "Leaders accept members and share contact details.")]):
        col.markdown(f'<div class="step"><div class="n">{n}</div><div><b>{h}</b><br><span style="color:#6a7194">{p}</span></div></div>',
                     unsafe_allow_html=True)
    section("Upcoming events", "Open to everyone")
    evs = public_events()[:3]
    for e in evs:
        event_card(e, key="land")
    if not evs:
        empty("📅", "No events yet. Check back soon.")
    st.markdown('<div class="foot">TeamUp · Student Skill and Team Matching Platform</div>', unsafe_allow_html=True)


def signup_form():
    with st.form("signup"):
        name = st.text_input("Full name *")
        email = st.text_input("Email *")
        c1, c2 = st.columns(2)
        pw = c1.text_input("Password * (6+ characters)", type="password")
        pw2 = c2.text_input("Confirm password *", type="password")
        c3, c4 = st.columns(2)
        year = c3.selectbox("Year *", YEARS)
        branch = c4.text_input("Branch / department *", placeholder="e.g. CSE")
        skills = skills_input("Your skills *", "su_skills")
        # Leader registration is explicit and protected by the private code.
        is_leader = st.checkbox("Register this account as a team leader", value=st.query_params.get("leader") == "1")
        code = st.text_input("Leader access code *", type="password", help="Required only for team-leader registration") if is_leader else ""
        if st.form_submit_button("Create account", type="primary"):
            errs = []
            if len(name.strip()) < 2: errs.append("Enter your full name.")
            if not valid_email(email.strip()): errs.append("Enter a valid email address.")
            if len(pw) < 6: errs.append("Password needs at least 6 characters.")
            if pw != pw2: errs.append("Passwords do not match.")
            if not branch.strip(): errs.append("Enter your branch.")
            if not split_skills(skills): errs.append("Add at least one skill.")
            if is_leader and not db.LEADER_CODE:
                errs.append("Leader registration is not configured yet. Ask the app administrator to set LEADER_CODE in Streamlit Secrets.")
            elif is_leader and code != db.LEADER_CODE:
                errs.append("Leader access code is incorrect.")
            if errors_or(errs):
                uid = db.create_user(name.strip(), email.strip(), pw, "leader" if is_leader else "student",
                                     year, branch.strip(), skills)
                if uid:
                    st.session_state.pop("page", None)
                    st.session_state.pop("_page_history", None)
                    st.session_state["uid"] = uid
                    st.rerun()
                st.error("That email already has an account. Log in instead.")


# ---------------- student pages ----------------
def student_dashboard(u):
    banner(f"Welcome back, {u['name'].split()[0]}", "Your next great team starts with the skills you bring.")
    sent = db.my_apps(u["id"], limit=4)
    today = date.today().isoformat()
    stats = st.columns(4)
    stats[0].metric("Groups you lead", db.count("groups", "owner_id=?", (u["id"],)))
    stats[1].metric("Pending reviews", db.pending_applications_for_owner(u["id"]))
    stats[2].metric("Applications sent", db.count("applications", "user_id=?", (u["id"],)))
    stats[3].metric("Upcoming events", db.count("events", "status='posted' AND date>=?", (today,)))

    section("Quick actions", "Jump straight into the things you use most.")
    actions = st.columns(4)
    actions[0].button("Explore events", on_click=go, args=("Explore events",), use_container_width=True)
    actions[1].button("Find a team", on_click=go, args=("Join groups",), use_container_width=True)
    actions[2].button("My applications", on_click=go, args=("Applications",), use_container_width=True)
    actions[3].button("Create a group", on_click=go, args=("Create group",), use_container_width=True)

    section("Your profile", "Keep your skills current so teams can find the right match.")
    with st.container(border=True, key="student_profile_summary"):
        pc1, pc2 = st.columns([3, 1])
        with pc1:
            st.markdown(f"**{html.escape(u['name'])}**")
            st.caption(f"{u['year'] or 'Year not set'} · {u['branch'] or 'Department not set'}")
            st.markdown(chips(u["skills"], u["skills"]), unsafe_allow_html=True)
        with pc2:
            st.button("Edit profile", on_click=go, args=("Profile",), use_container_width=True)

    section("Your applications", "Track the teams you've reached out to.")
    if sent:
        for a in sent[:4]:
            with st.container(border=True):
                c1, c2 = st.columns([3, 1])
                c1.markdown(f"**{html.escape(a['title'])}**")
                c1.caption(f"Leader: {html.escape(a['owner_name'])}")
                c2.markdown(pill_status(a["status"]), unsafe_allow_html=True)
    else:
        empty(" ", "You haven't applied to a group yet. Explore teams that match your skills.")

    section("Recommended teams", "Based on the skills listed in your profile.")
    groups = sorted(db.open_groups(u["id"], limit=60), key=lambda g: -match(g["skills"], u["skills"]))[:3]
    for g in groups:
        group_card(g, u, key="dash")
    if not groups:
        empty(" ", "No teams are available right now. You can create the first one.")

    section("Campus events", "A few upcoming opportunities.")
    upcoming = [e for e in public_events(limit=60) if e["date"] >= today][:3]
    for e in upcoming:
        event_card(e, key="dash_event")
    if not upcoming:
        empty(" ", "No upcoming events have been posted yet.")


def student_events(u):
    st.title("Explore events")
    st.caption("Discover workshops, hackathons and opportunities around campus.")
    total = db.count("events", "status='posted'")
    page_size = 12
    pages_total = max(1, (total + page_size - 1) // page_size)
    page = st.selectbox("Page", range(1, pages_total + 1), key="events_page")
    evs = public_events(limit=page_size, offset=(page - 1) * page_size)
    for e in evs:
        event_card(e, key="ev")
    if not evs:
        empty(" ", "No events posted yet.")
    with st.expander("Know about an event? Ask the leader to post it"):
        event_form(u, "request")


def profile_page(u):
    st.title("Your profile")
    st.caption("Your profile helps classmates and team leaders understand what you can contribute.")
    with st.container(border=True, key="profile_edit_card"):
        with st.form("profile_page_form"):
            c1, c2 = st.columns(2)
            current_year = u["year"] if u["year"] in YEARS else YEARS[0]
            year = c1.selectbox("Year", YEARS, index=YEARS.index(current_year))
            branch = c2.text_input("Branch / department", value=u["branch"] or "")
            skills = skills_input("Skills", "profile_page_skills", u["skills"])
            if st.form_submit_button("Save changes", type="primary"):
                if errors_or([] if split_skills(skills) else ["Add at least one skill."]):
                    db.update_profile(u["id"], year, branch.strip(), skills)
                    flash("Profile updated.")
                    st.rerun()


def applications_page(u):
    st.title("My applications")
    st.caption("Follow the status of every team application you've submitted.")
    total = db.count("applications", "user_id=?", (u["id"],))
    page_size = 12
    pages_total = max(1, (total + page_size - 1) // page_size)
    page = st.selectbox("Page", range(1, pages_total + 1), key="my_applications_page")
    items = db.my_apps(u["id"], limit=page_size, offset=(page - 1) * page_size)
    for item in items:
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            c1.markdown(f"**{html.escape(item['title'])}**")
            c1.caption(f"Team leader: {html.escape(item['owner_name'])}")
            c1.write(item["message"] or "")
            if item["status"] == "Accepted":
                c1.caption(f"Contact: {item['group_phone']}")
            c2.markdown(pill_status(item["status"]), unsafe_allow_html=True)
    if not items:
        empty(" ", "You haven't submitted any applications yet. Find a team to get started.")


def event_form(u, mode):
    with st.form(f"event_{mode}"):
        title = st.text_input("Event name *")
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Type *", EVENT_KINDS)
        day = c2.date_input("Date *", min_value=date.today())
        venue = st.text_input("Venue *", placeholder="Room, building or online link")
        info = st.text_area("Details *  (20 to 500 characters)", max_chars=500)
        link = st.text_input("Registration link (optional)", placeholder="https://")
        photo = upload_box(f"evp_{mode}")
        if st.form_submit_button("Post event" if mode == "post" else "Send request", type="primary"):
            errs = []
            if len(title.strip()) < 4: errs.append("Event name needs at least 4 characters.")
            if not venue.strip(): errs.append("Enter the venue.")
            if len(info.strip()) < 20: errs.append("Add a few more details (at least 20 characters).")
            if link.strip() and not re.match(r"https?://\S+$", link.strip()): errs.append("The link must start with http:// or https://")
            if errors_or(errs):
                with st.spinner("Publishing event..." if mode == "post" else "Sending request..."):
                    db.add_event(title.strip(), kind, day.isoformat(), venue.strip(), info.strip(), link.strip(),
                                 photo, "posted" if mode == "post" else "requested", None if mode == "post" else u["id"])
                    if mode == "post":
                        public_events.clear()
                if mode == "post":
                    flash("Success! Your event has been published.")
                    go("Events")
                else:
                    flash("Success! Your event request has been sent to the leader.")
                    go("Explore events")
                st.rerun()


def create_group_page(u):
    st.title("Create a group")
    with st.form("create_group"):
        title = st.text_input("Group or project name *")
        c1, c2 = st.columns(2)
        kind = c1.selectbox("Type *", GROUP_KINDS)
        size = c2.slider("Total team size (including you) *", 2, 8, 4)
        info = st.text_area("About the project *  (20 to 500 characters)", max_chars=500,
                            placeholder="What are you building and what will each member do?")
        skills = skills_input("Skills required *", "cg_skills")
        phone = st.text_input("Your contact number *", placeholder="10-digit mobile number",
                              help="Shown to people you accept.")
        photo = upload_box("cg_photo")
        if st.form_submit_button("Create group", type="primary"):
            errs = []
            if len(title.strip()) < 4: errs.append("Group name needs at least 4 characters.")
            if len(info.strip()) < 20: errs.append("Add a few more details (at least 20 characters).")
            if not split_skills(skills): errs.append("Add at least one required skill.")
            if not clean_phone(phone): errs.append("Enter a valid 10-digit mobile number.")
            if errors_or(errs):
                with st.spinner("Creating your group..."):
                    db.create_group(u["id"], title.strip(), kind, info.strip(), skills, size, clean_phone(phone), photo)
                flash("Success! Your group has been created. You can manage it under My groups.")
                go("My groups")
                st.rerun()


def join_page(u):
    st.title("Find your next team")
    st.caption("Search open projects by title, category or required skill.")
    q = st.text_input("Search groups and skills", placeholder="Try Python, design or hackathon", key="join_search")
    total = db.count_open_groups(u["id"], q)
    page_size = 12
    pages_total = max(1, (total + page_size - 1) // page_size)
    page = st.selectbox("Page", range(1, pages_total + 1), key="groups_page")
    groups = db.open_groups(u["id"], search=q, limit=page_size, offset=(page - 1) * page_size)
    groups.sort(key=lambda g: -match(g["skills"], u["skills"]))
    for g in groups:
        group_card(g, u, key="join")
    if not groups:
        empty(" ", "No groups match your search. Try a different skill or create a group.")


def my_groups_page(u):
    st.title("My groups")
    mine = db.my_groups(u["id"])
    if not mine:
        empty("🧩", "You have not created a group yet.")
        return
    by_id = {g["id"]: g for g in mine}
    gid = st.selectbox("Choose a group", list(by_id), format_func=lambda i: by_id[i]["title"] +
                       (f"  ({by_id[i]['pending']} new)" if by_id[i]["pending"] else ""))
    g = by_id[gid]
    apps = db.group_apps(gid)
    pend = [a for a in apps if a["status"] == "Pending"]
    team = [a for a in apps if a["status"] == "Accepted"]
    t_over, t_apps, t_team = st.tabs(["Overview", f"Applications ({len(pend)} new)", f"Team ({g['members']})"])
    with t_over:
        c1, c2 = st.columns([1, 3])
        with c1:
            photo_block(g["photo"], f"mg_ph{gid}", g["title"])
        with c2:
            st.caption(f"{g['kind']}  ·  team size {g['size']}")
            st.write(g["info"])
            have = u["skills"] + "," + ",".join(a["skills"] or "" for a in team)
            st.markdown("Skills needed: " + chips(g["skills"], have), unsafe_allow_html=True)
            st.caption("Yellow skills are covered by your team. Dashed ones are still missing.")
            st.progress(min(g["members"] / g["size"], 1.0), text=f"{g['members']} of {g['size']} members")
            if st.button("Delete this group", key=f"del{gid}"):
                db.delete_group(gid)
                flash("Group deleted.")
                st.rerun()
    with t_apps:
        if not apps:
            st.info("No applications yet. Share your group with classmates.")
        for label, status in (("Waiting for your decision", "Pending"), ("Accepted", "Accepted"), ("Rejected", "Rejected")):
            sel = [a for a in apps if a["status"] == status]
            if not sel:
                continue
            st.subheader(f"{label} ({len(sel)})")
            for a in sel:
                with st.expander(f"{a['name']}  ·  {match(g['skills'], a['skills'])}% skill match", expanded=status == "Pending"):
                    st.write(f"📞 {a['phone']}   ·   {a['year']}, {a['branch']}")
                    st.markdown("Skills: " + chips(a["skills"], g["skills"]), unsafe_allow_html=True)
                    st.write(a["message"])
                    if status == "Pending":
                        b1, b2, _ = st.columns([1, 1, 3])
                        if b1.button("Accept", key=f"acc{a['id']}", type="primary"):
                            err = db.decide(a["id"], "Accepted")
                            if err:
                                st.error(err)
                            else:
                                flash(f"{a['name']} joined your team.")
                                st.rerun()
                        if b2.button("Reject", key=f"rej{a['id']}"):
                            db.decide(a["id"], "Rejected")
                            flash("Application rejected.")
                            st.rerun()
    with t_team:
        st.write(f"**{u['name']}** (you, leader)  ·  📞 {g['phone']}")
        for a in team:
            st.write(f"**{a['name']}**  ·  📞 {a['phone']}  ·  {a['year']}, {a['branch']}  ·  {a['skills']}")
        if not team:
            st.caption("No members accepted yet.")


# ---------------- leader pages ----------------
def leader_dashboard(u):
    banner(f"Welcome, {u['name'].split()[0]}", "Manage campus events and keep student requests moving.")
    posted = db.events("posted", limit=60)
    requests = db.events("requested", limit=60)
    stats = st.columns(4)
    stats[0].metric("Published events", db.count("events", "status='posted'"))
    stats[1].metric("Pending requests", db.count("events", "status='requested'"))
    stats[2].metric("Student groups", db.count("groups"))
    stats[3].metric("Student accounts", db.count("users", "role='student'"))

    section("Quick actions", "Your most-used management tools.")
    actions = st.columns(2)
    actions[0].button("Create an event", on_click=go, args=("Post event",), use_container_width=True, type="primary")
    actions[1].button("Review event requests", on_click=go, args=("Event requests",), use_container_width=True)

    section("Requests needing attention", f"{len(requests)} waiting for review")
    for e in requests[:3]:
        with st.container(border=True):
            st.markdown(f"**{html.escape(e['title'])}**")
            st.caption(f"{nice(e['date'])} · {html.escape(e['venue'])} · requested by {html.escape(e['requester'] or 'Student')}")
    if not requests:
        empty(" ", "You're all caught up. There are no pending event requests.")

    section("Recently published events")
    for e in posted[:4]:
        event_card(e, u, key="leader_dash")
    if not posted:
        empty(" ", "No events have been published yet. Create your first event.")


def leader_events(u):
    st.title("Event management")
    total = db.count("events", "status='posted'")
    page_size = 12
    pages_total = max(1, (total + page_size - 1) // page_size)
    page = st.selectbox("Page", range(1, pages_total + 1), key="leader_events_page")
    for e in public_events(limit=page_size, offset=(page - 1) * page_size):
        event_card(e, u, key="le")


def leader_requests(u):
    st.title("Student event requests")
    total = db.count("events", "status='requested'")
    page_size = 12
    pages_total = max(1, (total + page_size - 1) // page_size)
    page = st.selectbox("Page", range(1, pages_total + 1), key="leader_requests_page")
    reqs = db.events("requested", limit=page_size, offset=(page - 1) * page_size)
    for e in reqs:
        with st.container(border=True, key=f"card_rq_{e['id']}"):
            c1, c2 = st.columns([1, 3])
            with c1:
                photo_block(e["photo"], f"rq_ph{e['id']}", e["title"])
            with c2:
                st.subheader(e["title"])
                st.caption(f"📅 {nice(e['date'])}  ·  📍 {e['venue']}  ·  sent by {e['requester']}")
                st.write(e["info"])
                b1, b2, _ = st.columns([1, 1, 3])
                if b1.button("Post it", key=f"rqp{e['id']}", type="primary"):
                    db.set_event_status(e["id"], "posted")
                    public_events.clear()
                    flash("Event posted.")
                    st.rerun()
                if b2.button("Reject", key=f"rqr{e['id']}"):
                    db.set_event_status(e["id"], "deleted")
                    public_events.clear()
                    flash("Request rejected.")
                    st.rerun()
    if not reqs:
        empty("📬", "No pending requests.")


# ---------------- router

def set_page(p):
    """Navigate to a valid page and remember the previous page for Back."""
    if p not in pages:
        return
    current = st.session_state.get("page", "Dashboard")
    if p != current:
        history = st.session_state.setdefault("_page_history", [])
        history.append(current)
        st.session_state["_page_history"] = history[-30:]
        st.session_state["page"] = p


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


def logout():
    # Callbacks run before Streamlit reruns the script, so identity and route
    # state are cleared before the logged-out screen is rendered.
    for key in list(st.session_state.keys()):
        if key != "dark_mode":
            st.session_state.pop(key, None)


uid = st.session_state.get("uid")
user = db.get_user(uid) if uid else None
if not user:
    st.session_state.pop("uid", None)
    st.session_state.pop("page", None)
    st.session_state.pop("_page_history", None)
    landing()
    st.stop()

if user["role"] == "leader":
    pages = {"Dashboard": leader_dashboard, "Events": leader_events,
             "Post event": lambda u: (st.title("Create event"), event_form(u, "post")),
             "Event requests": leader_requests}
else:
    pages = {"Dashboard": student_dashboard, "Explore events": student_events, "Join groups": join_page,
             "Applications": applications_page, "Create group": create_group_page,
             "My groups": my_groups_page, "Profile": profile_page}
ICONS = {"Dashboard": "⌂", "Events": "▦", "Explore events": "▦", "Post event": "+",
         "Event requests": "▤", "Create group": "+", "Join groups": "⌕",
         "My groups": "◫", "Profile": "◉", "Applications": "▤"}

choice = st.session_state.get("page", "Dashboard")
if choice not in pages:
    choice = "Dashboard"
    st.session_state["page"] = choice
history = st.session_state.get("_page_history", [])
can_go_back = bool(history) or choice != "Dashboard"

# Streamlit collapses its sidebar on narrow screens. These main-page controls
# keep navigation and logout available on Android and other small screens.
with st.container(key="teamup_top_nav"):
    nav_back, nav_home, nav_logout = st.columns([1, 1, 1])
    with nav_back:
        st.button("← Back", key="top_back", on_click=go_back,
                  disabled=not can_go_back, use_container_width=True)
    with nav_home:
        st.button("⌂ Home", key="top_home", on_click=go, args=("Dashboard",),
                  use_container_width=True)
    with nav_logout:
        st.button("🚪 Log out", key="top_logout", on_click=logout,
                  use_container_width=True)

# Expander navigation is more dependable than a popover on mobile browsers.
with st.expander("☰  Open navigation", expanded=False):
    st.toggle("Dark appearance", key="dark_mode")
    nav_cols = st.columns(2)
    for index, p in enumerate(pages):
        with nav_cols[index % 2]:
            st.button(f"{ICONS[p]}  {p}", key=f"top_nav_{p}",
                      type="primary" if p == choice else "secondary",
                      use_container_width=True, on_click=set_page, args=(p,))

with st.sidebar:
    st.markdown('<div class="brand">Team<span>Up</span></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="me"><span class="av">{html.escape(user["name"][:1].upper())}</span>'
                f'<div><b>{html.escape(user["name"])}</b><br><small>{user["role"].title()}</small></div></div>',
                unsafe_allow_html=True)
    for p in pages:
        st.button(f"{ICONS[p]}  {p}", key=f"nav_{p}", use_container_width=True,
                  type="primary" if p == choice else "secondary", on_click=set_page, args=(p,))
    st.divider()
    st.button("🚪  Log out", key="sidebar_logout", use_container_width=True, on_click=logout)
if msg := st.session_state.pop("flash", None):
    st.success(msg)
pages[choice](user)
