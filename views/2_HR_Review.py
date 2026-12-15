"""Step 5: HR approves or rejects (stored in MySQL)."""
import streamlit as st

from core import db, ui

ui.setup_page("HR Review", "✅")
ui.page_header("HR Review", "Review each shortlisted candidate and approve or reject them.",
               step="Step 2 of 4")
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

ui.section("Pending decision", len(pending))
if not pending:
    ui.empty_state("All caught up: no candidates are waiting for a decision.")
for c in pending:
    with ui.card(f"review_{c['id']}"):
        ui.candidate_card(c)
        note = st.text_input("Note (optional)", key=f"note_{c['id']}",
                             placeholder="Why approve or reject? Visible to the team.")
        a, r, _ = st.columns([1, 1, 4])
        if a.button("Approve", key=f"ap_{c['id']}", type="primary", icon=":material/check:",
                    width="stretch"):
            db.update_candidate_status(c["id"], "approved", note or None)
            st.rerun()
        if r.button("Reject", key=f"rj_{c['id']}", icon=":material/close:", width="stretch"):
            db.update_candidate_status(c["id"], "rejected", note or None)
            st.rerun()

ui.section("Decided", len(decided))
for c in decided:
    with st.expander(ui.candidate_header(c)):
        ui.candidate_card(c)
        if st.button("Undo decision", key=f"undo_{c['id']}", icon=":material/undo:"):
            db.update_candidate_status(c["id"], "shortlisted")
            st.rerun()
