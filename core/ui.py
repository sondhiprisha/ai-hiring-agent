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

# Small inline line icons (Lucide-style, MIT). Colour follows the surrounding text.
_ICONS = {
    "mail": '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/>',
    "phone": '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/>',
    "briefcase": '<rect width="20" height="14" x="2" y="7" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    "file": '<path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/>',
    "calendar": '<rect width="18" height="18" x="3" y="4" rx="2"/><line x1="16" x2="16" y1="2" y2="6"/><line x1="8" x2="8" y1="2" y2="6"/><line x1="3" x2="21" y1="10" y2="10"/>',
    "clock": '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    "user": '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    "link": '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
    "star": '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    "check": '<path d="M20 6 9 17l-5-5"/>',
    "award": '<circle cx="12" cy="8" r="6"/><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11"/>',
    "send": '<path d="m22 2-7 20-4-9-9-4Z"/><path d="M22 2 11 13"/>',
    "message": '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    "inbox": '<polyline points="22 12 16 12 14 15 10 15 8 12 2 12"/><path d="M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11z"/>',
    "mic": '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/>',
}


def icon(name: str, size: int = 14) -> str:
    return (f'<svg class="ha-ic" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
            f'{_ICONS[name]}</svg>')


_CSS = """
<style>
/* ================= layout ================= */
.block-container { padding-top: 2rem; padding-bottom: 5rem; max-width: 1180px; }
.stAppDeployButton { display: none; }
h1, h2, h3 { letter-spacing: -0.015em; }
.ha-ic { display: inline-block; vertical-align: -2px; flex: 0 0 auto; }

/* ================= page header ================= */
.ha-hero { position: relative; overflow: hidden;
  background: linear-gradient(125deg, #4338CA 0%, #5B4FF0 45%, #8B7CF8 100%);
  color: #fff; border-radius: 20px; padding: 28px 32px 24px; margin-bottom: 26px;
  box-shadow: 0 18px 40px -18px rgba(79, 70, 229, .55); }
.ha-hero::before, .ha-hero::after { content: ""; position: absolute; border-radius: 50%;
  pointer-events: none; }
.ha-hero::before { width: 320px; height: 320px; right: -90px; top: -150px;
  background: radial-gradient(circle, rgba(255,255,255,.22), rgba(255,255,255,0) 68%); }
.ha-hero::after { width: 220px; height: 220px; right: 160px; bottom: -150px;
  background: radial-gradient(circle, rgba(255,255,255,.14), rgba(255,255,255,0) 70%); }
.ha-hero h1 { color: #fff; font-size: 1.9rem; font-weight: 750; margin: 0; padding: 0; }
.ha-hero p { color: rgba(255,255,255,.88); margin: 6px 0 0; font-size: .98rem; max-width: 720px; }
.ha-hero .ha-modes { margin-top: 16px; display: flex; gap: 8px; flex-wrap: wrap; }
.ha-mode { background: rgba(255,255,255,.14); border: 1px solid rgba(255,255,255,.26);
  color: #fff; border-radius: 999px; padding: 4px 12px; font-size: .76rem; font-weight: 550;
  backdrop-filter: blur(4px); }
.ha-mode.warn { background: rgba(255, 247, 222, .96); color: #93370D; border-color: transparent; }
.ha-mode .dot { display: inline-block; width: 7px; height: 7px; border-radius: 50%;
  margin-right: 6px; vertical-align: 1px; }

/* step tracker inside the header */
.ha-steps { display: flex; gap: 6px; margin-bottom: 16px; flex-wrap: wrap; }
.ha-stp { display: flex; align-items: center; gap: 7px; font-size: .76rem; font-weight: 600;
  color: rgba(255,255,255,.7); padding: 4px 12px 4px 5px; border-radius: 999px;
  background: rgba(255,255,255,.08); }
.ha-stp .n { width: 20px; height: 20px; border-radius: 50%; display: flex; align-items: center;
  justify-content: center; background: rgba(255,255,255,.18); font-size: .7rem; }
.ha-stp.done { color: rgba(255,255,255,.92); }
.ha-stp.done .n { background: rgba(255,255,255,.9); color: #4F46E5; }
.ha-stp.cur { background: #fff; color: #4338CA; }
.ha-stp.cur .n { background: #4F46E5; color: #fff; }

/* ================= section titles ================= */
.ha-section { display: flex; align-items: center; gap: 10px; margin: 30px 0 4px; }
.ha-section h3 { margin: 0; padding: 0; font-size: 1.12rem; font-weight: 700; color: #1E2333; }
.ha-sub { color: #667085; font-size: .86rem; margin: 0 0 12px; }
.ha-count { background: #EEF0FF; color: #4338CA; border-radius: 999px;
  padding: 1px 10px; font-size: .78rem; font-weight: 650; }
.ha-gap { height: 8px; }

/* ================= stat cards ================= */
.ha-stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(138px, 1fr));
  gap: 14px; margin: 8px 0 6px; }
.ha-stat { background: #fff; border: 1px solid #E6E8F0; border-radius: 16px; padding: 16px 18px;
  box-shadow: 0 1px 2px rgba(16,24,40,.04); }
.ha-stat .top { display: flex; align-items: center; justify-content: space-between; }
.ha-stat .lbl { color: #667085; font-size: .8rem; font-weight: 550; }
.ha-stat .ib { width: 30px; height: 30px; border-radius: 9px; display: flex;
  align-items: center; justify-content: center; }
.ha-stat .val { font-size: 1.95rem; font-weight: 750; color: #1E2333; line-height: 1.15;
  margin-top: 8px; }
.ha-stat .sub { color: #98A2B3; font-size: .75rem; margin-top: 2px; }

/* ================= pipeline stages (dashboard) ================= */
.ha-stage { background: #fff; border: 1px solid #E6E8F0; border-radius: 16px;
  padding: 18px; min-height: 196px; box-shadow: 0 1px 2px rgba(16,24,40,.04); }
.ha-stage .num { width: 32px; height: 32px; border-radius: 10px;
  background: linear-gradient(135deg, #EEF0FF, #E0E3FF);
  color: #4F46E5; display: flex; align-items: center; justify-content: center;
  font-weight: 750; font-size: .9rem; margin-bottom: 12px; }
.ha-stage .t { font-weight: 700; font-size: 1rem; color: #1E2333; }
.ha-stage .d { color: #667085; font-size: .85rem; margin-top: 5px; line-height: 1.5; }

/* ================= job card ================= */
.ha-job { display: flex; gap: 16px; align-items: flex-start; }
.ha-job .ib { width: 46px; height: 46px; border-radius: 13px; flex: 0 0 auto;
  background: linear-gradient(135deg, #4F46E5, #8B7CF8); color: #fff;
  display: flex; align-items: center; justify-content: center; }
.ha-job .t { font-size: 1.12rem; font-weight: 700; color: #1E2333; }
.ha-job .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 6px; }
.ha-pill { display: inline-flex; align-items: center; gap: 5px; background: #F2F4F7;
  color: #475467; border-radius: 999px; padding: 3px 10px; font-size: .76rem; font-weight: 550; }
.ha-job .jd { color: #667085; font-size: .86rem; margin-top: 10px; line-height: 1.5; }

/* ================= candidate card ================= */
.ha-cand { display: flex; gap: 20px; align-items: flex-start; }
.ha-scorewrap { flex: 0 0 auto; display: flex; flex-direction: column; align-items: center;
  gap: 6px; width: 76px; }
.ha-score { width: 66px; height: 66px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center; }
.ha-score span { background: #fff; width: 52px; height: 52px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-weight: 750; font-size: 1.1rem; color: #1E2333; }
.ha-fit { font-size: .68rem; font-weight: 700; text-transform: uppercase; letter-spacing: .04em;
  border-radius: 6px; padding: 2px 6px; white-space: nowrap; }
.ha-cand .main { flex: 1 1 auto; min-width: 0; }
.ha-cand .head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ha-cand .rank { color: #98A2B3; font-weight: 650; font-size: .95rem; }
.ha-cand .name { font-size: 1.1rem; font-weight: 700; color: #1E2333; }
.ha-cand .meta { display: flex; flex-wrap: wrap; gap: 6px 16px; color: #667085;
  font-size: .83rem; margin-top: 5px; }
.ha-cand .meta span { display: inline-flex; align-items: center; gap: 5px; }
.ha-cand .summary { color: #344054; font-size: .88rem; margin-top: 12px; line-height: 1.55;
  background: #F8F9FC; border-left: 3px solid #C7C9F5; border-radius: 0 10px 10px 0;
  padding: 9px 12px; }
.ha-tag { display: inline-block; background: #FFF4E0; color: #B54708; border-radius: 6px;
  padding: 0 6px; font-size: .7rem; font-weight: 700; margin-right: 6px; vertical-align: 1px; }
.ha-skills { display: grid; grid-template-columns: 82px 1fr; gap: 8px 10px; margin-top: 12px;
  align-items: start; }
.ha-skills .k { font-size: .7rem; color: #98A2B3; font-weight: 700; text-transform: uppercase;
  letter-spacing: .05em; padding-top: 4px; }
.ha-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.ha-chip { border-radius: 8px; padding: 2px 9px; font-size: .77rem; font-weight: 550;
  border: 1px solid transparent; }
.ha-chip.ok { background: #ECFDF3; color: #067647; border-color: #D1FADF; }
.ha-chip.miss { background: #FEF3F2; color: #B42318; border-color: #FEE4E2; }
.ha-chip.more { background: #F2F4F7; color: #475467; border-color: #EAECF0; cursor: help; }
.ha-note { display: flex; gap: 8px; align-items: flex-start; margin-top: 12px; color: #475467;
  font-size: .84rem; background: #FFFBEB; border: 1px solid #FEF0C7; border-radius: 10px;
  padding: 8px 12px; }
.ha-note .ha-ic { color: #B54708; margin-top: 2px; }

/* ================= status badge ================= */
.ha-badge { display: inline-flex; align-items: center; gap: 5px; border-radius: 999px;
  padding: 2px 10px; font-size: .74rem; font-weight: 650; }
.ha-badge::before { content: ""; width: 6px; height: 6px; border-radius: 50%;
  background: currentColor; opacity: .8; }

/* ================= info tiles (interview details) ================= */
.ha-tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 10px; margin: 14px 0 4px; }
.ha-tile { display: flex; gap: 10px; align-items: center; background: #F8F9FC;
  border: 1px solid #EEF0F5; border-radius: 12px; padding: 10px 12px; min-width: 0; }
.ha-tile .ib { width: 32px; height: 32px; border-radius: 9px; background: #EEF0FF; color: #4F46E5;
  display: flex; align-items: center; justify-content: center; flex: 0 0 auto; }
.ha-tile .l { font-size: .7rem; color: #98A2B3; font-weight: 700; text-transform: uppercase;
  letter-spacing: .04em; }
.ha-tile .v { font-size: .86rem; color: #1E2333; font-weight: 600; line-height: 1.35;
  overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical;
  overflow: hidden; }

/* ================= empty state ================= */
.ha-empty { border: 1.5px dashed #D5D9E4; border-radius: 16px; padding: 28px 20px;
  text-align: center; color: #667085; background: #FCFCFE; font-size: .9rem; }
.ha-empty .ib { width: 44px; height: 44px; border-radius: 12px; background: #EEF0FF;
  color: #6366F1; display: flex; align-items: center; justify-content: center;
  margin: 0 auto 10px; }

/* ================= Streamlit widgets ================= */
/* cards */
[class*="st-key-card_"] { background: #fff; border-radius: 18px !important;
  border-color: #E6E8F0 !important; padding: 6px 4px;
  box-shadow: 0 1px 3px rgba(16,24,40,.05), 0 1px 2px rgba(16,24,40,.03);
  transition: box-shadow .2s ease, border-color .2s ease; }
[class*="st-key-card_"]:hover { box-shadow: 0 10px 28px -10px rgba(16,24,40,.16);
  border-color: #D9DCF5 !important; }

/* text inputs, selects, text areas, numbers, dates */
div[data-baseweb="input"], div[data-baseweb="base-input"], div[data-baseweb="textarea"],
div[data-baseweb="select"] > div {
  background-color: #fff !important; border-color: #D9DCE6 !important; border-radius: 10px !important; }
div[data-baseweb="input"] input, div[data-baseweb="textarea"] textarea { background: transparent !important; }
div[data-baseweb="input"]:focus-within, div[data-baseweb="textarea"]:focus-within,
div[data-baseweb="select"] > div:focus-within {
  border-color: #6366F1 !important; box-shadow: 0 0 0 3px rgba(99,102,241,.14) !important; }
[data-testid="stNumberInput"] button { background: #fff !important; }
[data-testid="stWidgetLabel"] p { font-weight: 550; color: #344054; font-size: .86rem; }

/* file uploader drop zone */
[data-testid="stFileUploaderDropzone"] { background: linear-gradient(180deg, #FAFAFF, #F3F3FE);
  border: 2px dashed #C7C9F5 !important; border-radius: 16px; padding: 30px 24px;
  transition: border-color .15s, background .15s; }
[data-testid="stFileUploaderDropzone"]:hover { border-color: #6366F1 !important; background: #F0F0FE; }

/* forms */
[data-testid="stForm"] { background: #FAFAFD; border: 1px solid #ECEEF4 !important;
  border-radius: 14px; padding: 16px 18px 12px; }

/* buttons */
.stButton button, .stDownloadButton button, [data-testid="stFormSubmitButton"] button,
[data-testid="stPageLink"] a {
  border-radius: 10px; font-weight: 600; transition: all .15s ease; }
button[data-testid="stBaseButton-primary"], button[data-testid="stBaseButton-primaryFormSubmit"] {
  background: linear-gradient(135deg, #4F46E5, #6D5BF6) !important; border: none !important;
  box-shadow: 0 6px 14px -6px rgba(79,70,229,.6); }
button[data-testid="stBaseButton-primary"]:hover,
button[data-testid="stBaseButton-primaryFormSubmit"]:hover {
  transform: translateY(-1px); box-shadow: 0 10px 20px -8px rgba(79,70,229,.65); }
button[data-testid="stBaseButton-secondary"], button[data-testid="stBaseButton-secondaryFormSubmit"] {
  background: #fff !important; border: 1px solid #D9DCE6 !important; }
button[data-testid="stBaseButton-secondary"]:hover,
button[data-testid="stBaseButton-secondaryFormSubmit"]:hover {
  border-color: #6366F1 !important; color: #4338CA !important; background: #F7F7FF !important; }
button:disabled { opacity: .55; box-shadow: none !important; transform: none !important; }
[data-testid="stPageLink"] a { padding: 4px 8px; }
[data-testid="stPageLink"] a:hover { background: #EEF0FF; }

/* expanders */
[data-testid="stExpander"] details { background: #fff; border: 1px solid #E6E8F0 !important;
  border-radius: 12px; }
[data-testid="stExpander"] summary { font-weight: 600; border-radius: 12px; }
[data-testid="stExpander"] summary:hover { background: #F8F9FC; }

/* tabs */
[data-baseweb="tab-list"] { gap: 6px; border-bottom: 1px solid #E6E8F0; }
button[data-baseweb="tab"] { font-weight: 600; padding: 8px 4px; }

/* tables */
[data-testid="stDataFrame"] { border: 1px solid #E6E8F0; border-radius: 14px; overflow: hidden;
  background: #fff; box-shadow: 0 1px 2px rgba(16,24,40,.04); }

/* progress bar */
[data-testid="stProgress"] div[role="progressbar"] > div > div {
  background: linear-gradient(90deg, #4F46E5, #8B7CF8) !important; }

/* alerts */
[data-testid="stAlert"] { border-radius: 12px; }

/* sidebar */
[data-testid="stSidebar"] { border-right: 1px solid #ECEEF4; }
[data-testid="stSidebarNavLink"] { border-radius: 9px; }
.ha-side { background: #F7F8FC; border: 1px solid #ECEEF4; border-radius: 12px; padding: 10px 12px;
  font-size: .78rem; color: #475467; margin-top: 8px; line-height: 1.7; }
.ha-side b { color: #1E2333; }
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
    on = '<span class="dot" style="background:#4ADE80"></span>'
    off = '<span class="dot" style="background:#F79009"></span>'
    pills = []
    if config.OFFLINE_MODE:
        pills.append(f'<span class="ha-mode warn">{off}AI offline: keyword scoring</span>')
    else:
        pills.append(f'<span class="ha-mode">{on}AI: {provider} · {escape(config.LLM_MODEL)}</span>')
    if config.EMAIL_DRY_RUN:
        pills.append(f'<span class="ha-mode warn">{off}Email dry run: saved to data/outbox</span>')
    else:
        pills.append(f'<span class="ha-mode">{on}Email: SMTP</span>')
    db_name = "SQLite" if config.DB_BACKEND == "sqlite" else "MySQL"
    pills.append(f'<span class="ha-mode">{on}Database: {db_name}</span>')
    pills.append(f'<span class="ha-mode">{on}LangGraph workflows</span>')
    return "".join(pills)


STEPS = ["Upload & Score", "HR Review", "Interviews", "Offer Letters"]


def page_header(title: str, subtitle: str, step: int | None = None):
    """Gradient header. `step` (1-4) shows the hiring-pipeline tracker with that step current."""
    tracker = ""
    if step:
        items = []
        for i, name in enumerate(STEPS, start=1):
            cls = "cur" if i == step else "done" if i < step else ""
            mark = "&#10003;" if i < step else str(i)
            items.append(f'<span class="ha-stp {cls}"><span class="n">{mark}</span>{name}</span>')
        tracker = f'<div class="ha-steps">{"".join(items)}</div>'
    st.markdown(
        f'<div class="ha-hero">{tracker}<h1>{escape(title)}</h1>'
        f'<p>{escape(subtitle)}</p><div class="ha-modes">{_mode_pills()}</div></div>',
        unsafe_allow_html=True,
    )


def section(title: str, count: int | None = None, subtitle: str | None = None):
    badge = f'<span class="ha-count">{count}</span>' if count is not None else ""
    sub = f'<div class="ha-sub">{escape(subtitle)}</div>' if subtitle else '<div class="ha-gap"></div>'
    st.markdown(f'<div class="ha-section"><h3>{escape(title)}</h3>{badge}</div>{sub}',
                unsafe_allow_html=True)


def empty_state(text: str, icon_name: str = "inbox"):
    st.markdown(f'<div class="ha-empty"><div class="ib">{icon(icon_name, 20)}</div>'
                f'{escape(text)}</div>', unsafe_allow_html=True)


def stat_cards(items: list[tuple]):
    """items = [(label, value, accent colour, icon name, sub-text or None), ...]"""
    cards = []
    for lbl, val, color, ic, sub in items:
        sub_html = f'<div class="sub">{escape(sub)}</div>' if sub else ""
        cards.append(
            f'<div class="ha-stat"><div class="top"><span class="lbl">{escape(lbl)}</span>'
            f'<span class="ib" style="background:{color}1A;color:{color}">{icon(ic, 16)}</span></div>'
            f'<div class="val">{val}</div>{sub_html}</div>')
    st.markdown(f'<div class="ha-stats">{"".join(cards)}</div>', unsafe_allow_html=True)


def info_tiles(items: list[tuple[str, str, str]]):
    """items = [(icon name, label, value), ...] e.g. interview details."""
    tiles = "".join(
        f'<div class="ha-tile"><span class="ib">{icon(ic, 16)}</span><div style="min-width:0">'
        f'<div class="l">{escape(lbl)}</div><div class="v" title="{escape(str(val))}">'
        f'{escape(str(val))}</div></div></div>' for ic, lbl, val in items)
    st.markdown(f'<div class="ha-tiles">{tiles}</div>', unsafe_allow_html=True)


def job_card(job: dict, candidates: int, shortlisted: int):
    created = job.get("created_at")
    created_txt = f"{created:%d %b %Y}" if hasattr(created, "strftime") else ""
    jd = " ".join((job.get("description") or "").split())
    jd = jd[:230] + ("..." if len(jd) > 230 else "")
    pills = [f'<span class="ha-pill">{icon("star", 12)}Shortlist top {job["top_n"]}</span>',
             f'<span class="ha-pill">{icon("users", 12)}{candidates} candidates</span>',
             f'<span class="ha-pill">{icon("check", 12)}{shortlisted} shortlisted</span>']
    if created_txt:
        pills.append(f'<span class="ha-pill">{icon("calendar", 12)}Created {created_txt}</span>')
    st.markdown(
        f'<div class="ha-job"><div class="ib">{icon("briefcase", 22)}</div><div style="min-width:0">'
        f'<div class="t">{escape(job["title"])}</div><div class="chips">{"".join(pills)}</div>'
        f'<div class="jd">{escape(jd)}</div></div></div>', unsafe_allow_html=True)


def status_badge(status: str) -> str:
    fg, bg = _STATUS_COLORS.get(status, ("#475467", "#EAECF0"))
    return (f'<span class="ha-badge" style="color:{fg};background:{bg}">'
            f'{escape(STATUS_LABEL.get(status, status))}</span>')


def _fit(score) -> tuple[str, str, str]:
    """(label, text colour, background) for a score."""
    if score is None:
        return "Not scored", "#475467", "#F2F4F7"
    s = float(score)
    if s >= 75:
        return "Strong fit", "#067647", "#ECFDF3"
    if s >= 50:
        return "Possible fit", "#B54708", "#FFFAEB"
    return "Weak fit", "#B42318", "#FEF3F2"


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
    counts = db.pipeline_counts(job_id)
    waiting = counts.get("shortlisted", 0)
    st.sidebar.markdown(
        f'<div class="ha-side"><b>{sum(counts.values())}</b> candidates · '
        f'<b>{waiting}</b> waiting for HR<br><b>{counts.get("interview_scheduled", 0)}</b> interviewing · '
        f'<b>{counts.get("offered", 0)}</b> offers sent</div>', unsafe_allow_html=True)
    return db.get_job(job_id)


def candidate_header(c: dict):
    """Plain-text one-liner, used for expander labels."""
    score = "-" if c.get("score") is None else f"{float(c['score']):.0f}/100"
    rank = f"#{c['rank_position']} · " if c.get("rank_position") else ""
    return f"{rank}{c.get('name') or c['file_name']} · {score} · {STATUS_LABEL.get(c['status'], c['status'])}"


def candidate_card(c: dict, max_chips: int = 10):
    """Candidate card: score ring + fit label, name, status, contact row, summary,
    matched/missing skills (capped, with '+N more'), HR note. All resume text is escaped."""
    score = c.get("score")
    pct = 0 if score is None else max(0, min(100, float(score)))
    ring = f"conic-gradient({_score_color(score)} {pct * 3.6}deg, #EEF0F5 0deg)"
    score_txt = "–" if score is None else f"{float(score):.0f}"
    fit, fit_fg, fit_bg = _fit(score)

    name = escape(c.get("name") or c["file_name"])
    rank = f'<span class="rank">#{int(c["rank_position"])}</span>' if c.get("rank_position") else ""
    meta = []
    if c.get("email"):
        meta.append(f'<span>{icon("mail")}{escape(c["email"])}</span>')
    if c.get("phone"):
        meta.append(f'<span>{icon("phone")}{escape(str(c["phone"]))}</span>')
    if c.get("experience_years") is not None:
        meta.append(f'<span>{icon("briefcase")}{float(c["experience_years"]):g} yrs experience</span>')
    meta.append(f'<span>{icon("file")}{escape(c["file_name"])}</span>')

    def chips(items, cls):
        items = [str(x) for x in items or []]
        shown, rest = items[:max_chips], items[max_chips:]
        html = "".join(f'<span class="ha-chip {cls}">{escape(x)}</span>' for x in shown)
        if rest:
            html += (f'<span class="ha-chip more" title="{escape(", ".join(rest))}">'
                     f'+{len(rest)} more</span>')
        return html

    matched, missing = c.get("matched_skills") or [], c.get("missing_skills") or []
    rows = ""
    if matched:
        rows += f'<span class="k">Matched {len(matched)}</span><div class="ha-chips">{chips(matched, "ok")}</div>'
    if missing:
        rows += f'<span class="k">Missing {len(missing)}</span><div class="ha-chips">{chips(missing, "miss")}</div>'
    skills = f'<div class="ha-skills">{rows}</div>' if rows else ""

    summary = ""
    if c.get("summary"):
        text, tag = c["summary"], ""
        if text.startswith("[OFFLINE keyword score]"):
            text, tag = text[len("[OFFLINE keyword score]"):].strip(), '<span class="ha-tag">OFFLINE SCORE</span>'
        summary = f'<div class="summary">{tag}{escape(text)}</div>'
    note = (f'<div class="ha-note">{icon("message")}<span><b>HR note:</b> {escape(c["hr_note"])}</span></div>'
            if c.get("hr_note") else "")

    st.markdown(
        f'<div class="ha-cand"><div class="ha-scorewrap"><div class="ha-score" style="background:{ring}">'
        f'<span>{score_txt}</span></div><span class="ha-fit" style="color:{fit_fg};background:{fit_bg}">'
        f'{fit}</span></div>'
        f'<div class="main"><div class="head">{rank}<span class="name">{name}</span>'
        f'{status_badge(c["status"])}</div><div class="meta">{"".join(meta)}</div>'
        f'{summary}{skills}{note}</div></div>',
        unsafe_allow_html=True,
    )


# Backwards-compatible name used by older page code.
candidate_details = candidate_card
