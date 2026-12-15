"""Dashboard: hiring funnel for the selected job + overview of the four stages."""
import streamlit as st

from core import db, ui

ui.setup_page("Dashboard", "🧑‍💼")
ui.page_header("AI Hiring Agent",
               "Screen resumes, shortlist the best fits, schedule interviews and send offers, "
               "all in one place.")

if not ui.db_ok():
    st.stop()

job = ui.job_selector()

# ---------------- Funnel for the selected job ----------------
if job:
    counts = db.pipeline_counts(job["id"])
    total = sum(counts.values())
    past = lambda *s: sum(counts.get(x, 0) for x in s)  # noqa: E731
    ui.section(f"{job['title']}: hiring funnel")
    ui.stat_cards([
        ("Candidates", total, "#98A2B3"),
        ("Shortlisted", past("shortlisted", "approved", "interview_scheduled", "selected",
                             "not_selected", "offered"), "#6366F1"),
        ("Approved by HR", past("approved", "interview_scheduled", "selected", "not_selected",
                                "offered"), "#12B76A"),
        ("Interviewing", past("interview_scheduled"), "#06AED4"),
        ("Selected", past("selected", "offered"), "#7A5AF8"),
        ("Offers sent", past("offered"), "#039855"),
    ])
    issues = past("rejected", "not_selected", "score_failed", "extraction_failed")
    if issues:
        st.caption(f"{past('rejected')} rejected by HR · {past('not_selected')} not selected after "
                   f"interview · {past('score_failed', 'extraction_failed')} failed to process")
else:
    ui.empty_state("No job openings yet. Create your first one on the Upload & Score page.")

# ---------------- How it works ----------------
ui.section("How it works")
stages = [
    ("1", "Upload & Score", "Paste the job description, upload PDF resumes. AI scores each one "
     "and shortlists the top N.", "views/1_Upload_and_Score.py"),
    ("2", "HR Review", "Read each shortlisted profile with matched and missing skills, then "
     "approve or reject.", "views/2_HR_Review.py"),
    ("3", "Interviews", "Schedule interviews with a calendar invite and generate tailored "
     "interview questions.", "views/3_Interviews.py"),
    ("4", "Offer Letters", "Generate a PDF offer letter for selected candidates, review it "
     "and email it.", "views/4_Offer_Letters.py"),
]
cols = st.columns(4)
for col, (num, title, desc, page) in zip(cols, stages):
    with col:
        st.markdown(f'<div class="ha-stage"><div class="num">{num}</div><div class="t">{title}</div>'
                    f'<div class="d">{desc}</div></div>', unsafe_allow_html=True)
        st.page_link(page, label=f"Open {title}", icon=":material/arrow_forward:")

# ---------------- The AI workflow (drawn from the real LangGraph graphs) ----------------
ui.section("AI workflow (LangGraph)")
st.caption("Generated from the compiled graphs in core/graphs/. Purple steps run automatically; "
           "amber steps pause the workflow until HR acts. Dashed arrows are decisions.")
from core import workflow  # noqa: E402
from core.graphs.screening import screening_graph  # noqa: E402

t1, t2 = st.tabs(["Screening (per upload batch)", "Hiring (per candidate)"])
with t1:
    st.graphviz_chart(ui.graph_dot(screening_graph))
    st.caption("analyse_resume runs once per resume, in parallel (fan-out with LangGraph Send).")
with t2:
    st.graphviz_chart(ui.graph_dot(workflow.get_graph()))
    st.caption("Each candidate has its own saved workflow thread, so a paused step survives "
               "closing the browser or restarting the app.")
