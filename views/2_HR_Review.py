"""Step 5: HR approves or rejects. Each decision resumes the candidate's LangGraph workflow."""
import streamlit as st

from core import db, ui, workflow

ui.setup_page("HR Review", "✅")
ui.page_header("HR Review", "Review each shortlisted candidate and approve or reject them.",
               step=2)
if not ui.db_ok():
    st.stop()
job = ui.job_selector()
if not job:
    st.stop()

show_all = st.toggle("Show all ranked candidates (not only the shortlist)", value=False,
                     help="If HR rejects the shortlist, approve the next-best candidates from here.")
statuses = ["shortlisted", "scored", "approved", "rejected"] if show_all else \
           ["shortlisted", "approved", "rejected"]
cands = db.list_candidates(job["id"], statuses)

if not cands:
    ui.empty_state("Nobody to review yet. Upload and score resumes on the Upload & Score page.")
    st.stop()

pending = [c for c in cands if c["status"] in ("shortlisted", "scored")]
decided = [c for c in cands if c["status"] in ("approved", "rejected")]

ui.section("Pending decision", len(pending), subtitle="Approve to move a candidate to interviews, or reject with a note.")
if not pending:
    ui.empty_state("All caught up: no candidates are waiting for a decision.")
for c in pending:
    with ui.card(f"review_{c['id']}"):
        ui.candidate_card(c)
        note = st.text_input("Note (optional)", key=f"note_{c['id']}",
                             placeholder="Why approve or reject? Visible to the team.")
        a, r, _ = st.columns([1, 1, 4])
        # Each button resumes this candidate's LangGraph workflow, paused at hr_review.
        if a.button("Approve", key=f"ap_{c['id']}", type="primary", icon=":material/check:",
                    width="stretch"):
            ui.run_step(workflow.hr_decision, c["id"], "approved", note or None)
        if r.button("Reject", key=f"rj_{c['id']}", icon=":material/close:", width="stretch"):
            ui.run_step(workflow.hr_decision, c["id"], "rejected", note or None)

ui.section("Decided", len(decided), subtitle="Already approved or rejected. Undo puts them back in review.")
for c in decided:
    with st.expander(ui.candidate_header(c)):
        ui.candidate_card(c)
        ui.workflow_history(c["id"])
        if st.button("Undo decision", key=f"undo_{c['id']}", icon=":material/undo:"):
            ui.run_step(workflow.reset, c["id"], "shortlisted")
