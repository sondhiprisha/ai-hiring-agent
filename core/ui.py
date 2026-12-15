"""Shared Streamlit helpers used by every page: theme CSS, headers, cards, badges.

Anything that comes from a resume or HR input is passed through html.escape before
it is placed inside custom HTML, so uploaded content can't inject markup.
"""
from html import escape

import streamlit as st

from core import config, db

STATUS_LABEL = {
    "extraction_failed": "Unreadable PDF",
    "score_failed": "Scoring failed",
    "scored": "Scored",
    "shortlisted": "Shortlisted",
    "approved": "Approved",
    "rejected": "Rejected",
    "interview_scheduled": "Interview scheduled",
    "selected": "Selected",
    "not_selected": "Not selected",
    "offered": "Offer sent",
}

# status -> (text colour, background colour)
_STATUS_COLORS = {
    "extraction_failed": ("#B42318", "#FEE4E2"),
    "score_failed": ("#B54708", "#FEF0C7"),
    "scored": ("#475467", "#EAECF0"),
    "shortlisted": ("#4338CA", "#E0E7FF"),
    "approved": ("#067647", "#DCFAE6"),
    "rejected": ("#B42318", "#FEE4E2"),
    "interview_scheduled": ("#0E7090", "#CFF9FE"),
    "selected": ("#6E3FF3", "#EDE7FF"),
    "not_selected": ("#475467", "#EAECF0"),
    "offered": ("#067647", "#D1FADF"),
}

_CSS = """
<style>
/* ---------- layout ---------- */
.block-container { padding-top: 2.2rem; padding-bottom: 4rem; max-width: 1200px; }
.stAppDeployButton { display: none; }
h1, h2, h3 { letter-spacing: -0.01em; }

/* ---------- page header ---------- */
.ha-hero {
  background: linear-gradient(120deg, #4F46E5 0%, #6D5BF6 55%, #8B7CF8 100%);
  color: #fff; border-radius: 18px; padding: 26px 30px; margin-bottom: 22px;
  box-shadow: 0 10px 30px -12px rgba(79, 70, 229, .45);
}
.ha-hero .ha-step { font-size: .78rem; font-weight: 600; letter-spacing: .08em;
  text-transform: uppercase; opacity: .85; margin-bottom: 6px; }
.ha-hero h1 { color: #fff; font-size: 1.85rem; font-weight: 700; margin: 0; padding: 0; }
.ha-hero p { color: rgba(255,255,255,.88); margin: 6px 0 0; font-size: .98rem; }
.ha-hero .ha-modes { margin-top: 14px; display: flex; gap: 8px; flex-wrap: wrap; }
.ha-mode { background: rgba(255,255,255,.16); border: 1px solid rgba(255,255,255,.28);
  color: #fff; border-radius: 999px; padding: 3px 11px; font-size: .78rem; font-weight: 500; }
.ha-mode.warn { background: rgba(254, 240, 199, .95); color: #93370D; border-color: transparent; }

/* ---------- section titles ---------- */
.ha-section { display: flex; align-items: center; gap: 10px; margin: 26px 0 12px; }
.ha-section h3 { margin: 0; padding: 0; font-size: 1.15rem; font-weight: 650; }
.ha-count { background: #E0E7FF; color: #4338CA; border-radius: 999px;
  padding: 1px 10px; font-size: .8rem; font-weight: 600; }

/* ---------- stat cards ---------- */
.ha-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 14px; margin: 6px 0 8px; }
.ha-stat { background: #fff; border: 1px solid #E2E5EE; border-radius: 14px; padding: 16px 18px; }
.ha-stat .lbl { color: #667085; font-size: .8rem; font-weight: 500; }
.ha-stat .val { font-size: 1.9rem; font-weight: 700; color: #1E2333; line-height: 1.2; margin-top: 4px; }
.ha-stat .bar { height: 4px; border-radius: 4px; margin-top: 10px; }

/* ---------- pipeline stages (home) ---------- */
.ha-stage { background: #fff; border: 1px solid #E2E5EE; border-radius: 14px;
  padding: 18px; min-height: 196px; }
.ha-stage .num { width: 30px; height: 30px; border-radius: 9px; background: #EEF0FF;
  color: #4F46E5; display: flex; align-items: center; justify-content: center;
  font-weight: 700; font-size: .9rem; margin-bottom: 10px; }
.ha-stage .t { font-weight: 650; font-size: 1rem; color: #1E2333; }
.ha-stage .d { color: #667085; font-size: .85rem; margin-top: 4px; line-height: 1.45; }

/* ---------- candidate card ---------- */
.ha-cand { display: flex; gap: 18px; align-items: flex-start; }
.ha-score { flex: 0 0 auto; width: 64px; height: 64px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center; }
.ha-score span { background: #fff; width: 50px; height: 50px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-weight: 700; font-size: 1.05rem; color: #1E2333; }
.ha-cand .main { flex: 1 1 auto; min-width: 0; }
.ha-cand .name { font-size: 1.08rem; font-weight: 650; color: #1E2333; }
.ha-cand .meta { color: #667085; font-size: .85rem; margin-top: 2px; }
.ha-cand .summary { color: #344054; font-size: .9rem; margin-top: 8px; line-height: 1.5; }
.ha-cand .note { color: #667085; font-size: .85rem; margin-top: 6px; font-style: italic; }
.ha-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
.ha-chip { border-radius: 999px; padding: 2px 10px; font-size: .78rem; font-weight: 500; }
.ha-chip.ok { background: #DCFAE6; color: #067647; }
.ha-chip.miss { background: #FEE4E2; color: #B42318; }
.ha-chip-lbl { font-size: .75rem; color: #667085; font-weight: 600; margin-top: 10px;
  text-transform: uppercase; letter-spacing: .05em; }

/* ---------- status badge ---------- */
.ha-badge { display: inline-block; border-radius: 999px; padding: 2px 10px;
  font-size: .76rem; font-weight: 600; vertical-align: middle; margin-left: 8px; }

/* ---------- empty state ---------- */
.ha-empty { border: 1.5px dashed #D0D5DD; border-radius: 14px; padding: 22px;
  text-align: center; color: #667085; background: #FBFBFE; font-size: .92rem; }

/* ---------- streamlit widgets ---------- */
[data-testid="stExpander"] details { background: #fff; border-radius: 12px; }
[class*="st-key-card_"] { background: #fff; box-shadow: 0 1px 2px rgba(16, 24, 40, .04); }
[data-testid="stForm"] { background: #FBFBFE; }
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button {
  font-weight: 600; }
</style>
"""


def setup_page(title: str, icon: str):
    """Call first on every page: page config, theme CSS, and the result of the last action."""
    st.set_page_config(page_title=f"{title} · AI Hiring Agent", page_icon=icon, layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)
    flash = st.session_state.pop("flash", None)
    if flash:
        st.toast(flash, icon=":material/check_circle:")


def run_step(fn, *args, **kwargs):
    """Run a LangGraph workflow action (core.workflow.*). On success, remember its
    message and rerun the page; on failure, show the error and keep the page."""
    from core import workflow

    try:
        with st.spinner("Working..."):
            msg = fn(*args, **kwargs)
    except workflow.WorkflowError as exc:
        st.error(str(exc))
        return
    except Exception as exc:
        st.error(f"Something went wrong: {exc}")
        return
    st.session_state["flash"] = msg or "Done."
    st.rerun()


_HUMAN_STEPS = {"hr_review", "schedule_interview", "interview_outcome", "prepare_offer",
                "send_offer"}


def graph_dot(compiled) -> str:
    """Graphviz DOT for a compiled LangGraph, drawn from the graph itself.
    Purple = automatic step, amber = pauses for HR (interrupt), dashed = conditional edge."""
    g = compiled.get_graph()
    lines = ['digraph G {', 'rankdir=TB; bgcolor="transparent"; nodesep=0.35; ranksep=0.35;',
             'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, '
             'color="#C7C9F5", fillcolor="#EEF0FF", fontcolor="#1E2333"];',
             'edge [color="#98A2B3", arrowsize=0.7, fontname="Helvetica", fontsize=9];']
    for node_id in g.nodes:
        if node_id in ("__start__", "__end__"):
            label = "START" if node_id == "__start__" else "END"
            lines.append(f'"{node_id}" [label="{label}", shape=oval, fillcolor="#1E2333", '
                         f'fontcolor="white", color="#1E2333"];')
        elif node_id in _HUMAN_STEPS:
            lines.append(f'"{node_id}" [label="{node_id}\\n(waits for HR)", fillcolor="#FEF0C7", '
                         f'color="#F79009"];')
        else:
            lines.append(f'"{node_id}" [label="{node_id}"];')
    for e in g.edges:
        style = ' [style=dashed]' if e.conditional else ''
        lines.append(f'"{e.source}" -> "{e.target}"{style};')
    lines.append("}")
    return "\n".join(lines)


def workflow_history(cid: int):
    """Collapsible audit trail of the candidate's LangGraph workflow."""
    from core import workflow

    steps = workflow.history(cid)
    if steps:
        with st.expander(f"Workflow history ({len(steps)} steps)", icon=":material/timeline:"):
            for s in steps:
                st.caption(s)


def card(key: str):
    """White bordered card container (styled via its st-key-card_* class)."""
    return st.container(border=True, key=f"card_{key}")


def _mode_pills() -> str:
    provider = "Claude" if config.LLM_PROVIDER == "claude" else "DeepSeek"
    pills = []
    if config.OFFLINE_MODE:
        pills.append('<span class="ha-mode warn">AI offline: keyword scoring</span>')
    else:
        pills.append(f'<span class="ha-mode">AI: {provider} · {escape(config.LLM_MODEL)}</span>')
    if config.EMAIL_DRY_RUN:
        pills.append('<span class="ha-mode warn">Email dry run: saved to data/outbox</span>')
    else:
        pills.append('<span class="ha-mode">Email: SMTP</span>')
    db_name = "SQLite" if config.DB_BACKEND == "sqlite" else "MySQL"
    pills.append(f'<span class="ha-mode">Database: {db_name}</span>')
    return "".join(pills)


def page_header(title: str, subtitle: str, step: str | None = None):
    step_html = f'<div class="ha-step">{escape(step)}</div>' if step else ""
    st.markdown(
        f'<div class="ha-hero">{step_html}<h1>{escape(title)}</h1>'
        f'<p>{escape(subtitle)}</p><div class="ha-modes">{_mode_pills()}</div></div>',
        unsafe_allow_html=True,
    )


def section(title: str, count: int | None = None):
    badge = f'<span class="ha-count">{count}</span>' if count is not None else ""
    st.markdown(f'<div class="ha-section"><h3>{escape(title)}</h3>{badge}</div>',
                unsafe_allow_html=True)


def empty_state(text: str):
    st.markdown(f'<div class="ha-empty">{escape(text)}</div>', unsafe_allow_html=True)


def stat_cards(items: list[tuple[str, int, str]]):
    """items = [(label, value, accent colour), ...]"""
    cards = "".join(
        f'<div class="ha-stat"><div class="lbl">{escape(lbl)}</div>'
        f'<div class="val">{val}</div><div class="bar" style="background:{color}"></div></div>'
        for lbl, val, color in items
    )
    st.markdown(f'<div class="ha-stats">{cards}</div>', unsafe_allow_html=True)


def status_badge(status: str) -> str:
    fg, bg = _STATUS_COLORS.get(status, ("#475467", "#EAECF0"))
    return (f'<span class="ha-badge" style="color:{fg};background:{bg}">'
            f'{escape(STATUS_LABEL.get(status, status))}</span>')


def _score_color(score) -> str:
    if score is None:
        return "#D0D5DD"
    s = float(score)
    return "#12B76A" if s >= 75 else "#F79009" if s >= 50 else "#F04438"


def db_ok() -> bool:
    try:
        db.list_jobs()
        return True
    except Exception as exc:
        if config.DB_BACKEND == "sqlite":
            st.error(f"Cannot open the SQLite database at {config.SQLITE_PATH}: {exc}")
        else:
            st.error(f"Cannot connect to MySQL: {exc}\n\nCheck DB_* settings in .env and run "
                     f"`python scripts/init_db.py`.")
        return False


def job_selector():
    """Sidebar job picker. Returns the selected job row or None."""
    jobs = db.list_jobs()
    if not jobs:
        st.sidebar.info("No jobs yet. Create one on the Upload & Score page.")
        return None
    ids = [j["id"] for j in jobs]
    labels = {j["id"]: f"{j['title']} · {j['candidate_count']} candidates" for j in jobs}
    current = st.session_state.get("job_id")
    index = ids.index(current) if current in ids else 0
    job_id = st.sidebar.selectbox("Job opening", ids, index=index, format_func=labels.get)
    st.session_state["job_id"] = job_id
    return db.get_job(job_id)


def candidate_header(c: dict):
    """Plain-text one-liner, used for expander labels."""
    score = "-" if c.get("score") is None else f"{float(c['score']):.0f}/100"
    rank = f"#{c['rank_position']} · " if c.get("rank_position") else ""
    return f"{rank}{c.get('name') or c['file_name']} · {score} · {STATUS_LABEL.get(c['status'], c['status'])}"


def candidate_card(c: dict):
    """Rich candidate card: score ring, status badge, contact, summary, skill chips."""
    score = c.get("score")
    pct = 0 if score is None else max(0, min(100, float(score)))
    ring = f"conic-gradient({_score_color(score)} {pct * 3.6}deg, #EEF0F5 0deg)"
    score_txt = "–" if score is None else f"{float(score):.0f}"

    name = escape(c.get("name") or c["file_name"])
    rank = f'<span style="color:#667085;font-weight:500">#{int(c["rank_position"])}&nbsp;</span>' \
        if c.get("rank_position") else ""
    meta = " · ".join(escape(str(x)) for x in (
        c.get("email"), c.get("phone"),
        f"{c['experience_years']} yrs experience" if c.get("experience_years") is not None else None,
        c["file_name"],
    ) if x)

    def chips(items, cls):
        return "".join(f'<span class="ha-chip {cls}">{escape(str(s))}</span>' for s in items or [])

    matched, missing = c.get("matched_skills") or [], c.get("missing_skills") or []
    skills = ""
    if matched:
        skills += f'<div class="ha-chip-lbl">Matched skills</div><div class="ha-chips">{chips(matched, "ok")}</div>'
    if missing:
        skills += f'<div class="ha-chip-lbl">Missing skills</div><div class="ha-chips">{chips(missing, "miss")}</div>'
    summary = f'<div class="summary">{escape(c["summary"])}</div>' if c.get("summary") else ""
    note = f'<div class="note">HR note: {escape(c["hr_note"])}</div>' if c.get("hr_note") else ""

    st.markdown(
        f'<div class="ha-cand"><div class="ha-score" style="background:{ring}"><span>{score_txt}</span></div>'
        f'<div class="main"><div class="name">{rank}{name}{status_badge(c["status"])}</div>'
        f'<div class="meta">{meta}</div>{summary}{skills}{note}</div></div>',
        unsafe_allow_html=True,
    )


# Backwards-compatible name used by older page code.
candidate_details = candidate_card
